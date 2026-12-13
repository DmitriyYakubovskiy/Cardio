using System;
using System.Collections.Generic;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace SmartExport.DataAccess.Migrations
{
    /// <inheritdoc />
    public partial class RemoveCustomCdaProfiles : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "fk_cda_files_templates_forced_template_id",
                table: "cda_files");

            migrationBuilder.DropTable(
                name: "template_fields");

            migrationBuilder.DropTable(
                name: "template_values");

            migrationBuilder.DropTable(
                name: "cda_templates");

            migrationBuilder.DropIndex(
                name: "ix_cda_files_forced_template_id",
                table: "cda_files");

            migrationBuilder.DropColumn(
                name: "forced_template_id",
                table: "cda_files");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<int>(
                name: "forced_template_id",
                table: "cda_files",
                type: "integer",
                nullable: true);

            migrationBuilder.CreateTable(
                name: "cda_templates",
                columns: table => new
                {
                    id = table.Column<int>(type: "integer", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    based_on_id = table.Column<int>(type: "integer", nullable: true),
                    created_by_id = table.Column<int>(type: "integer", nullable: false),
                    code = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    description = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    min_row_matches = table.Column<int>(type: "integer", nullable: false),
                    published_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    required_columns = table.Column<List<string>>(type: "text[]", nullable: false),
                    row_names = table.Column<List<string>>(type: "text[]", nullable: false),
                    status = table.Column<int>(type: "integer", nullable: false),
                    text_markers = table.Column<List<string>>(type: "text[]", nullable: false),
                    title = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    title_pattern = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    version = table.Column<int>(type: "integer", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_cda_templates", x => x.id);
                    table.ForeignKey(
                        name: "fk_cda_templates_asp_net_users_created_by_id",
                        column: x => x.created_by_id,
                        principalTable: "AspNetUsers",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "fk_cda_templates_cda_templates_based_on_id",
                        column: x => x.based_on_id,
                        principalTable: "cda_templates",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "template_values",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    cda_file_id = table.Column<int>(type: "integer", nullable: false),
                    card_id = table.Column<int>(type: "integer", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    feature_code = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    quote = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    sample_time = table.Column<DateTime>(type: "timestamp without time zone", nullable: true),
                    section_title = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    template_id = table.Column<int>(type: "integer", nullable: false),
                    template_version = table.Column<int>(type: "integer", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    value = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_template_values", x => x.id);
                    table.ForeignKey(
                        name: "fk_template_values_cda_files_cda_file_id",
                        column: x => x.cda_file_id,
                        principalTable: "cda_files",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "template_fields",
                columns: table => new
                {
                    id = table.Column<int>(type: "integer", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    template_id = table.Column<int>(type: "integer", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    feature_code = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    method = table.Column<int>(type: "integer", nullable: false),
                    parameter = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    value_column = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_template_fields", x => x.id);
                    table.ForeignKey(
                        name: "fk_template_fields_templates_template_id",
                        column: x => x.template_id,
                        principalTable: "cda_templates",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "ix_cda_files_forced_template_id",
                table: "cda_files",
                column: "forced_template_id");

            migrationBuilder.CreateIndex(
                name: "ix_cda_templates_based_on_id",
                table: "cda_templates",
                column: "based_on_id");

            migrationBuilder.CreateIndex(
                name: "ix_cda_templates_code_version",
                table: "cda_templates",
                columns: new[] { "code", "version" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_cda_templates_created_by_id",
                table: "cda_templates",
                column: "created_by_id");

            migrationBuilder.CreateIndex(
                name: "ix_cda_templates_status",
                table: "cda_templates",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "ix_template_fields_template_id",
                table: "template_fields",
                column: "template_id");

            migrationBuilder.CreateIndex(
                name: "ix_template_values_cda_file_id",
                table: "template_values",
                column: "cda_file_id");

            migrationBuilder.CreateIndex(
                name: "ix_template_values_template_id_sample_time",
                table: "template_values",
                columns: new[] { "template_id", "sample_time" });

            migrationBuilder.AddForeignKey(
                name: "fk_cda_files_templates_forced_template_id",
                table: "cda_files",
                column: "forced_template_id",
                principalTable: "cda_templates",
                principalColumn: "id",
                onDelete: ReferentialAction.Restrict);
        }
    }
}
