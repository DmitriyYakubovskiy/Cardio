FROM python:3.12-slim AS proto
WORKDIR /build
RUN python -m pip install --no-cache-dir grpcio-tools==1.85.0
COPY SmartExport/Protos/extraction.proto .
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. extraction.proto

FROM python:3.12-slim
WORKDIR /app
COPY --from=tools requirements-grpc.txt .
RUN python -m pip install --no-cache-dir -r requirements-grpc.txt
COPY --from=proto /build/extraction_pb2.py /build/extraction_pb2_grpc.py ./
COPY --from=tools extraction ./extraction
COPY --from=tools grpc_server.py process_cda.py ./

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 50051
ENTRYPOINT ["python", "-m", "grpc_server"]
CMD ["--listen", "0.0.0.0:50051"]
