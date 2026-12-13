using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace SmartExport.DataAccess.Migrations
{
    /// <inheritdoc />
    public partial class AddCdaEncounters : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AlterColumn<int>(
                name: "cda_file_id",
                table: "lab_measurements",
                type: "integer",
                nullable: true,
                oldClrType: typeof(int),
                oldType: "integer");

            migrationBuilder.AddColumn<int>(
                name: "encounter_id",
                table: "lab_measurements",
                type: "integer",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "source_section",
                table: "lab_measurements",
                type: "text",
                nullable: true);

            migrationBuilder.AlterColumn<int>(
                name: "cda_file_id",
                table: "anamnesis_values",
                type: "integer",
                nullable: true,
                oldClrType: typeof(int),
                oldType: "integer");

            migrationBuilder.AddColumn<int>(
                name: "encounter_id",
                table: "anamnesis_values",
                type: "integer",
                nullable: true);

            migrationBuilder.CreateTable(
                name: "cda_encounters",
                columns: table => new
                {
                    id = table.Column<int>(type: "integer", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    cda_file_id = table.Column<int>(type: "integer", nullable: false),
                    section_key = table.Column<string>(type: "text", nullable: false),
                    title = table.Column<string>(type: "text", nullable: false),
                    date = table.Column<DateOnly>(type: "date", nullable: true),
                    effective_time = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_cda_encounters", x => x.id);
                    table.ForeignKey(
                        name: "fk_cda_encounters_cda_files_cda_file_id",
                        column: x => x.cda_file_id,
                        principalTable: "cda_files",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "ix_lab_measurements_encounter_id",
                table: "lab_measurements",
                column: "encounter_id");

            migrationBuilder.AddCheckConstraint(
                name: "ck_lab_measurements_owner",
                table: "lab_measurements",
                sql: "num_nonnulls(cda_file_id, encounter_id) = 1");

            migrationBuilder.CreateIndex(
                name: "ix_anamnesis_values_encounter_id",
                table: "anamnesis_values",
                column: "encounter_id");

            migrationBuilder.AddCheckConstraint(
                name: "ck_anamnesis_values_owner",
                table: "anamnesis_values",
                sql: "num_nonnulls(cda_file_id, encounter_id) = 1");

            migrationBuilder.CreateIndex(
                name: "ix_cda_encounters_cda_file_id_section_key",
                table: "cda_encounters",
                columns: new[] { "cda_file_id", "section_key" },
                unique: true);

            migrationBuilder.AddForeignKey(
                name: "fk_anamnesis_values_cda_encounters_encounter_id",
                table: "anamnesis_values",
                column: "encounter_id",
                principalTable: "cda_encounters",
                principalColumn: "id",
                onDelete: ReferentialAction.Cascade);

            migrationBuilder.AddForeignKey(
                name: "fk_lab_measurements_cda_encounters_encounter_id",
                table: "lab_measurements",
                column: "encounter_id",
                principalTable: "cda_encounters",
                principalColumn: "id",
                onDelete: ReferentialAction.Cascade);

            AttachResultTablesToEncounters(migrationBuilder);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            ReturnResultTablesToFiles(migrationBuilder);

            migrationBuilder.DropForeignKey(
                name: "fk_anamnesis_values_cda_encounters_encounter_id",
                table: "anamnesis_values");

            migrationBuilder.DropForeignKey(
                name: "fk_lab_measurements_cda_encounters_encounter_id",
                table: "lab_measurements");

            migrationBuilder.DropTable(
                name: "cda_encounters");

            migrationBuilder.DropIndex(
                name: "ix_lab_measurements_encounter_id",
                table: "lab_measurements");

            migrationBuilder.DropIndex(
                name: "ix_anamnesis_values_encounter_id",
                table: "anamnesis_values");

            migrationBuilder.DropColumn(
                name: "encounter_id",
                table: "lab_measurements");

            migrationBuilder.DropColumn(
                name: "source_section",
                table: "lab_measurements");

            migrationBuilder.DropColumn(
                name: "encounter_id",
                table: "anamnesis_values");

            migrationBuilder.AlterColumn<int>(
                name: "cda_file_id",
                table: "lab_measurements",
                type: "integer",
                nullable: false,
                oldClrType: typeof(int),
                oldType: "integer",
                oldNullable: true);

            migrationBuilder.AlterColumn<int>(
                name: "cda_file_id",
                table: "anamnesis_values",
                type: "integer",
                nullable: false,
                oldClrType: typeof(int),
                oldType: "integer",
                oldNullable: true);

            AddResultTables.CreateLabTable(migrationBuilder, "other");
            AddResultTables.CreateReadView(migrationBuilder);
            AddResultTables.CreateRebuildFunction(migrationBuilder);
            migrationBuilder.Sql("SELECT rebuild_result_tables(NULL);");
        }

        private static string[] FixedPanels => AddResultTables.PanelCodes.Where(code => code != "other").ToArray();

        private static void AttachResultTablesToEncounters(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql("""
                DROP VIEW lab_results;
                DROP FUNCTION rebuild_result_tables(integer);
                DROP TABLE lab_other;
                ALTER TABLE anamnesis DROP CONSTRAINT anamnesis_pkey;
                """);
            AddOwner(migrationBuilder, "anamnesis", "cda_file_id, encounter_id");

            foreach (var panel in FixedPanels)
            {
                var table = $"lab_{panel}";
                migrationBuilder.Sql($"ALTER TABLE {table} DROP CONSTRAINT {table}_cda_file_id_sample_time_key;");
                AddOwner(migrationBuilder, table, "cda_file_id, encounter_id, sample_time");
            }

            migrationBuilder.Sql($"""
                CREATE VIEW lab_other AS
                SELECT m.*
                FROM lab_measurements m
                WHERE m.panel NOT IN ({SqlList(FixedPanels)});
                """);
            CreateLabView(migrationBuilder);
            CreateRebuildFunction(migrationBuilder);
        }

        private static void AddOwner(MigrationBuilder migrationBuilder, string table, string key)
        {
            migrationBuilder.Sql($"""
                ALTER TABLE {table}
                    ALTER COLUMN cda_file_id DROP NOT NULL,
                    ADD COLUMN encounter_id integer REFERENCES cda_encounters(id) ON DELETE CASCADE,
                    ADD CONSTRAINT ck_{table}_owner CHECK (num_nonnulls(cda_file_id, encounter_id) = 1),
                    ADD CONSTRAINT uq_{table}_owner UNIQUE NULLS NOT DISTINCT ({key});
                CREATE INDEX ix_{table}_encounter ON {table} (encounter_id) WHERE encounter_id IS NOT NULL;
                """);
        }

        private static void CreateLabView(MigrationBuilder migrationBuilder)
        {
            var queries = FixedPanels.Select(panel => $"""
                SELECT '{panel}'::text AS panel, COALESCE(l.cda_file_id, e.cda_file_id) AS cda_file_id, l.sample_time,
                       jsonb_strip_nulls(to_jsonb(l) - ARRAY['cda_file_id', 'encounter_id', 'sample_time', 'extra_values', 'column_order'])
                           || l.extra_values AS values,
                       l.column_order
                FROM lab_{panel} l
                LEFT JOIN cda_encounters e ON e.id = l.encounter_id
                """).Append("""
                SELECT m.panel, COALESCE(m.cda_file_id, e.cda_file_id) AS cda_file_id, m.sample_time,
                       jsonb_object_agg(m.indicator, COALESCE(trim_scale(m.number)::text, m.value)) AS values,
                       jsonb_object_agg(m.indicator, m.id) AS column_order
                FROM (
                    SELECT DISTINCT ON (cda_file_id, encounter_id, panel, sample_time, COALESCE(code, name))
                           cda_file_id, encounter_id, panel, sample_time, COALESCE(code, name) AS indicator, number, value, id
                    FROM lab_other
                    ORDER BY cda_file_id, encounter_id, panel, sample_time, COALESCE(code, name), id
                ) m
                LEFT JOIN cda_encounters e ON e.id = m.encounter_id
                GROUP BY m.panel, m.cda_file_id, e.cda_file_id, m.encounter_id, m.sample_time
                """);
            migrationBuilder.Sql("CREATE VIEW lab_results AS\n" + string.Join("\nUNION ALL\n", queries) + ";");
        }

        private static void CreateRebuildFunction(MigrationBuilder migrationBuilder)
        {
            var labInserts = FixedPanels.Select(panel => $$"""
                DELETE FROM lab_{{panel}} WHERE cda_file_id = file_id OR encounter_id = ANY(encounter_ids);
                INSERT INTO lab_{{panel}}
                SELECT result.*
                FROM (
                    SELECT cda_file_id, encounter_id, sample_time,
                           jsonb_object_agg(indicator, value) AS values,
                           jsonb_object_agg(indicator, id) AS column_order
                    FROM (
                        SELECT DISTINCT ON (cda_file_id, encounter_id, sample_time, COALESCE(code, name))
                               cda_file_id, encounter_id, sample_time, COALESCE(code, name) AS indicator, id,
                               COALESCE(trim_scale(number)::text, value) AS value
                        FROM lab_measurements
                        WHERE panel = '{{panel}}' AND (cda_file_id = file_id OR encounter_id = ANY(encounter_ids))
                        ORDER BY cda_file_id, encounter_id, sample_time, COALESCE(code, name), id
                    ) first_measurements
                    GROUP BY cda_file_id, encounter_id, sample_time
                ) l
                CROSS JOIN LATERAL jsonb_populate_record(NULL::lab_{{panel}}, l.values || jsonb_build_object(
                    'cda_file_id', l.cda_file_id, 'encounter_id', l.encounter_id, 'sample_time', l.sample_time,
                    'extra_values', l.values - ARRAY[{{SqlList(AddResultTables.ColumnsFor(panel))}}]::text[],
                    'column_order', l.column_order
                )) result;
                """);
            migrationBuilder.Sql($$"""
                CREATE FUNCTION rebuild_result_tables(file_id integer) RETURNS void LANGUAGE plpgsql AS $rebuild$
                DECLARE
                    encounter_ids integer[];
                BEGIN
                    SELECT ARRAY(SELECT id FROM cda_encounters WHERE cda_file_id = file_id) INTO encounter_ids;

                    DELETE FROM anamnesis WHERE cda_file_id = file_id OR encounter_id = ANY(encounter_ids);
                    INSERT INTO anamnesis
                    SELECT result.*
                    FROM (
                        SELECT cda_file_id, encounter_id, jsonb_object_agg(feature_code, value ORDER BY id) AS values
                        FROM anamnesis_values
                        WHERE cda_file_id = file_id OR encounter_id = ANY(encounter_ids)
                        GROUP BY cda_file_id, encounter_id
                    ) a
                    CROSS JOIN LATERAL jsonb_populate_record(NULL::anamnesis, a.values || jsonb_build_object(
                        'cda_file_id', a.cda_file_id, 'encounter_id', a.encounter_id,
                        'extra_values', a.values - ARRAY[{{SqlList(AddResultTables.HistoryColumns)}}]::text[]
                    )) result;

                    {{string.Join("\n", labInserts)}}
                END;
                $rebuild$;
                """);
        }

        private static void ReturnResultTablesToFiles(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql("""
                DROP VIEW lab_results;
                DROP VIEW lab_other;
                DROP FUNCTION rebuild_result_tables(integer);

                ALTER TABLE lab_measurements DROP CONSTRAINT ck_lab_measurements_owner;
                ALTER TABLE anamnesis_values DROP CONSTRAINT ck_anamnesis_values_owner;
                UPDATE lab_measurements m
                SET cda_file_id = e.cda_file_id, encounter_id = NULL
                FROM cda_encounters e WHERE e.id = m.encounter_id;
                UPDATE anamnesis_values a
                SET cda_file_id = e.cda_file_id, encounter_id = NULL
                FROM cda_encounters e WHERE e.id = a.encounter_id;
                """);
            foreach (var table in FixedPanels.Select(panel => $"lab_{panel}").Prepend("anamnesis"))
            {
                migrationBuilder.Sql($"""
                    TRUNCATE {table};
                    ALTER TABLE {table} DROP CONSTRAINT ck_{table}_owner, DROP CONSTRAINT uq_{table}_owner,
                        DROP COLUMN encounter_id, ALTER COLUMN cda_file_id SET NOT NULL;
                    """);
            }
            migrationBuilder.Sql("ALTER TABLE anamnesis ADD PRIMARY KEY (cda_file_id);");
            foreach (var panel in FixedPanels)
            {
                migrationBuilder.Sql($"ALTER TABLE lab_{panel} ADD UNIQUE NULLS NOT DISTINCT (cda_file_id, sample_time);");
            }
        }

        private static string SqlList(IEnumerable<string> values) =>
            string.Join(", ", values.Select(value => "'" + value.Replace("'", "''") + "'"));
    }
}
