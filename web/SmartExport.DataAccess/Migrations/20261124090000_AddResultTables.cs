using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;
using SmartExport.DataAccess.Contexts;

namespace SmartExport.DataAccess.Migrations;

[DbContext(typeof(AppDbContext))]
[Migration("20261124090000_AddResultTables")]
public sealed partial class AddResultTables : Migration
{
    protected override void Up(MigrationBuilder migrationBuilder)
    {
        // The existing value tables preserve the original measurements and evidence for every CDA version.
        migrationBuilder.Sql("LOCK TABLE anamnesis_values, lab_measurements IN SHARE ROW EXCLUSIVE MODE;");
        migrationBuilder.Sql($"""
            CREATE TABLE anamnesis (
                cda_file_id integer PRIMARY KEY REFERENCES cda_files(id) ON DELETE CASCADE,
                extra_values jsonb NOT NULL,
                {TextColumns(AnamnesisColumns)}
            );
            """);

        foreach (var panel in LabColumns.Keys)
        {
            CreateLabTable(migrationBuilder, panel);
        }

        CreateReadView(migrationBuilder);
        CreateRebuildFunction(migrationBuilder);
        migrationBuilder.Sql("SELECT rebuild_result_tables(NULL);");
    }

    internal static void CreateLabTable(MigrationBuilder migrationBuilder, string panel)
    {
        var columns = LabColumns[panel];
        var table = $"lab_{panel}";
        var panelDefinition = panel == "other" ? "panel text NOT NULL," : "";
        var uniqueKey = panel == "other" ? "cda_file_id, panel, sample_time" : "cda_file_id, sample_time";
        var fields = columns.Length == 0 ? "" : $"{TextColumns(columns)},";
        migrationBuilder.Sql($"""
            CREATE TABLE {table} (
                cda_file_id integer NOT NULL REFERENCES cda_files(id) ON DELETE CASCADE,
                sample_time timestamp without time zone,
                {panelDefinition}
                extra_values jsonb NOT NULL,
                column_order jsonb NOT NULL,
                {fields}
                UNIQUE NULLS NOT DISTINCT ({uniqueKey})
            );
            CREATE INDEX ix_{table}_sample_time ON {table} (sample_time DESC, cda_file_id);
            """);
    }

    internal static IEnumerable<string> PanelCodes => LabColumns.Keys;

    internal static IReadOnlyCollection<string> HistoryColumns => AnamnesisColumns;

    internal static IReadOnlyCollection<string> ColumnsFor(string panel) => LabColumns[panel];

    internal static void CreateReadView(MigrationBuilder migrationBuilder)
    {
        var panelQueries = new List<string>();
        foreach (var panel in LabColumns.Keys)
        {
            var table = $"lab_{panel}";
            var panelValue = panel == "other" ? "l.panel" : $"'{panel}'::text";
            panelQueries.Add($"""
                SELECT {panelValue} AS panel, l.cda_file_id, l.sample_time,
                       jsonb_strip_nulls(to_jsonb(l) - ARRAY['cda_file_id', 'sample_time', 'panel', 'extra_values', 'column_order'])
                           || l.extra_values AS values,
                       l.column_order
                FROM {table} l
                """);
        }

        migrationBuilder.Sql("CREATE VIEW lab_results AS\n" + string.Join("\nUNION ALL\n", panelQueries) + ";");
    }

    internal static void CreateRebuildFunction(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.Sql($$"""
            CREATE FUNCTION rebuild_result_tables(file_id integer) RETURNS void LANGUAGE plpgsql AS $rebuild$
            DECLARE
                panel_code text;
                target_table text;
                indicator_columns text[];
                panels constant text[] := ARRAY[{{string.Join(", ", LabColumns.Keys.Select(panel => $"'{panel}'"))}}];
            BEGIN
                IF file_id IS NOT NULL THEN
                    DELETE FROM anamnesis WHERE cda_file_id = file_id;
                END IF;

                INSERT INTO anamnesis
                SELECT result.*
                FROM (
                    SELECT a.cda_file_id, jsonb_object_agg(a.feature_code, a.value ORDER BY a.id) AS values
                    FROM anamnesis_values a
                    WHERE file_id IS NULL OR a.cda_file_id = file_id
                    GROUP BY a.cda_file_id
                ) a
                CROSS JOIN LATERAL jsonb_populate_record(NULL::anamnesis, a.values || jsonb_build_object(
                    'cda_file_id', a.cda_file_id,
                    'extra_values', a.values - ARRAY[{{string.Join(", ", AnamnesisColumns.Select(SqlString))}}]
                )) result;

                FOREACH panel_code IN ARRAY panels LOOP
                    target_table := 'lab_' || panel_code;
                    IF file_id IS NOT NULL THEN
                        EXECUTE format('DELETE FROM %I WHERE cda_file_id = $1', target_table) USING file_id;
                    END IF;

                    SELECT coalesce(array_agg(attname::text), ARRAY[]::text[])
                    INTO indicator_columns
                    FROM pg_attribute
                    WHERE attrelid = target_table::regclass AND attnum > 0 AND NOT attisdropped
                      AND attname NOT IN ('cda_file_id', 'sample_time', 'panel', 'extra_values', 'column_order');

                    EXECUTE format($panel$
                        INSERT INTO %1$I
                        SELECT result.*
                        FROM (
                            SELECT cda_file_id, panel, sample_time,
                                   jsonb_object_agg(indicator, value) AS values,
                                   jsonb_object_agg(indicator, id) AS column_order
                            FROM (
                                SELECT DISTINCT ON (cda_file_id, panel, sample_time, coalesce(code, name))
                                       cda_file_id, panel, sample_time, coalesce(code, name) AS indicator, id,
                                       coalesce(trim_scale(number)::text, value) AS value
                                FROM lab_measurements
                                WHERE ($1 IS NULL OR cda_file_id = $1)
                                  AND CASE WHEN $2 = 'other' THEN panel = $2 OR NOT (panel = ANY($3))
                                           ELSE panel = $2 END
                                ORDER BY cda_file_id, panel, sample_time, coalesce(code, name), id
                            ) first_measurements
                            GROUP BY cda_file_id, panel, sample_time
                        ) l
                        CROSS JOIN LATERAL jsonb_populate_record(NULL::%1$I, l.values || jsonb_build_object(
                            'cda_file_id', l.cda_file_id, 'panel', l.panel, 'sample_time', l.sample_time,
                            'extra_values', l.values - $4, 'column_order', l.column_order
                        )) result
                        $panel$, target_table) USING file_id, panel_code, panels, indicator_columns;
                END LOOP;
            END;
            $rebuild$;

            """);
    }

    protected override void Down(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.Sql("DROP FUNCTION rebuild_result_tables(integer); DROP VIEW lab_results; DROP TABLE anamnesis;");
        foreach (var panel in LabColumns.Keys)
        {
            migrationBuilder.Sql($"DROP TABLE lab_{panel};");
        }
    }

    private static string SqlString(string value) => "'" + value.Replace("'", "''") + "'";

    private static string TextColumns(IEnumerable<string> columns) => string.Join(",\n", columns.Select(column =>
        "\"" + column.Replace("\"", "\"\"") + "\" text"));
}
