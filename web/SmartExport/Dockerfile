# Веб-приложение «Умной выгрузки». Python-обработчик собирается как отдельный сервис.

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY Directory.Build.props ./
COPY SmartExport.DataAccess/SmartExport.DataAccess.csproj SmartExport.DataAccess/
COPY SmartExport/SmartExport.csproj SmartExport/
RUN dotnet restore SmartExport/SmartExport.csproj
COPY SmartExport.DataAccess/ SmartExport.DataAccess/
COPY SmartExport/ SmartExport/
RUN dotnet publish SmartExport/SmartExport.csproj -c Release -o /out --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:10.0
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgssapi-krb5-2 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=build /out .
RUN mkdir -p /data/keys && chown -R app:app /data

ENV ASPNETCORE_HTTP_PORTS=8080 \
    Storage__KeysFolder=/data/keys

USER app
EXPOSE 8080
ENTRYPOINT ["dotnet", "SmartExport.dll"]
