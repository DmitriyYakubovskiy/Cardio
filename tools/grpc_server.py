"""gRPC-сервис разбора CDA для SmartExport."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import logging
import signal
from xml.etree.ElementTree import ParseError

from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from google.protobuf.json_format import ParseDict
import grpc
from grpc_health.v1 import health, health_pb2, health_pb2_grpc

import extraction_pb2
import extraction_pb2_grpc
from extraction.common.cda import HL7, read_cda_root
from process_cda import extract_document


MAX_CDA_BYTES = 200 * 1024 * 1024
MAX_MESSAGE_BYTES = MAX_CDA_BYTES + 1024 * 1024


class CdaExtractor(extraction_pb2_grpc.CdaExtractorServicer):
    def Extract(self, request, context):
        cda = request.cda
        if not cda or len(cda) > MAX_CDA_BYTES:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, 'Недопустимый размер CDA')

        try:
            root = fromstring(cda, forbid_dtd=True)
        except (ParseError, DefusedXmlException):
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, 'Некорректный XML CDA')
        if root.tag != HL7 + 'ClinicalDocument':
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, 'Неверный корневой элемент CDA')

        try:
            result = extract_document(read_cda_root(root, 'CDA по gRPC'))
            return ParseDict(result, extraction_pb2.ExtractReply())
        except Exception as error:
            logging.error('Сбой разбора CDA (%s)', type(error).__name__)
            context.abort(grpc.StatusCode.INTERNAL, 'Сбой разбора CDA')


def serve(address):
    with ThreadPoolExecutor(max_workers=2) as executor:
        server = grpc.server(executor, options=[
            ('grpc.max_receive_message_length', MAX_MESSAGE_BYTES),
            ('grpc.max_send_message_length', MAX_MESSAGE_BYTES),
        ])
        extraction_pb2_grpc.add_CdaExtractorServicer_to_server(CdaExtractor(), server)
        readiness = health.HealthServicer()
        health_pb2_grpc.add_HealthServicer_to_server(readiness, server)
        server.add_insecure_port(address)

        def stop(*_):
            readiness.enter_graceful_shutdown()
            server.stop(grace=5)

        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        server.start()
        logging.info('Сервис разбора CDA запущен на %s', address)
        server.wait_for_termination()


def check(address):
    with grpc.insecure_channel(address) as channel:
        try:
            result = health_pb2_grpc.HealthStub(channel).Check(health_pb2.HealthCheckRequest(), timeout=3)
        except grpc.RpcError:
            return 1
        return int(result.status != health_pb2.HealthCheckResponse.SERVING)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--listen', default='127.0.0.1:50051')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.check:
        raise SystemExit(check(args.listen))
    logging.basicConfig(level=logging.INFO)
    serve(args.listen)
