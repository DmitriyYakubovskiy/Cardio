# Фейковая МИС: отправляет CDA из смонтированной папки /cda в приложение с заданной интенсивностью.
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY SmartExport.FakeMis/SmartExport.FakeMis.csproj SmartExport.FakeMis/
RUN dotnet restore SmartExport.FakeMis/SmartExport.FakeMis.csproj
COPY SmartExport.FakeMis/ SmartExport.FakeMis/
RUN dotnet publish SmartExport.FakeMis/SmartExport.FakeMis.csproj -c Release -o /out --no-restore

FROM mcr.microsoft.com/dotnet/runtime:10.0
WORKDIR /app
COPY --from=build /out .
ENV FakeMis__SourceFolder=/cda
USER app
ENTRYPOINT ["dotnet", "SmartExport.FakeMis.dll"]
