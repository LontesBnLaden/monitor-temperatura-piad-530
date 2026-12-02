"use strict";

const assert = require("assert");
const Excel = require("./excel_export");

async function main() {
  const coverImage = Buffer.from(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADUlEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC",
    "base64",
  );
  const workbook = Excel.buildXlsx({
    readings: [
      {at:Date.UTC(2025, 0, 1, 10), zone:"Recepción", temp:24.9, note:"Dentro del rango"},
      {at:Date.UTC(2025, 0, 1, 11), zone:"Almacenamiento", temp:25, note:"Revisar < sensor & equipo"},
    ],
    zones:["Recepción", "Almacenamiento", "Despacho"],
    limit:25,
    generatedAt:"01/01/2025, 11:30",
    filters:"Solo alertas",
    coverImage:new Uint8Array(coverImage),
  });
  assert.strictEqual(workbook.type, Excel.XLSX_MIME);
  const bytes = Buffer.from(await workbook.arrayBuffer());
  assert.strictEqual(bytes.readUInt32LE(0), 0x04034B50);
  assert.strictEqual(bytes.readUInt32LE(bytes.length - 22), 0x06054B50);
  const archive = bytes.toString("utf8");
  [
    "xl/workbook.xml",
    "xl/worksheets/sheet1.xml",
    "xl/worksheets/sheet2.xml",
    "xl/media/cover.png",
    'name="Resumen"',
    'name="Lecturas"',
    "Revisar &lt; sensor &amp; equipo",
    'conditionalFormatting sqref="G12:G14"',
    'orientation="landscape"',
    "ALERTA",
  ].forEach(value => assert(archive.includes(value), `Falta contenido del informe: ${value}`));

  if (process.argv[2]) require("fs").writeFileSync(process.argv[2], bytes);
  console.log("Exportación XLSX: prueba correcta.");
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
