"use strict";

const XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
const textEncoder = new TextEncoder();

function xmlEscape(value) {
  return String(value)
    .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

function columnName(index) {
  let name = "";
  while (index > 0) {
    const remainder = (index - 1) % 26;
    name = String.fromCharCode(65 + remainder) + name;
    index = Math.floor((index - 1) / 26);
  }
  return name;
}

function cellXml(reference, value, style = 0) {
  if (value === null || value === undefined) {
    return `<c r="${reference}" s="${style}"/>`;
  }
  if (typeof value === "number" && Number.isFinite(value)) {
    return `<c r="${reference}" s="${style}"><v>${value}</v></c>`;
  }
  return `<c r="${reference}" s="${style}" t="inlineStr"><is><t xml:space="preserve">${xmlEscape(value)}</t></is></c>`;
}

function rowXml(rowNumber, cells, height) {
  const heightAttribute = height ? ` ht="${height}" customHeight="1"` : "";
  const contents = cells.map(cell => {
    const reference = `${columnName(cell.column)}${rowNumber}`;
    return cellXml(reference, cell.value, cell.style);
  }).join("");
  return `<row r="${rowNumber}"${heightAttribute}>${contents}</row>`;
}

function excelDate(timestamp) {
  const date = new Date(timestamp);
  const localTimeAsUtc = Date.UTC(
    date.getFullYear(), date.getMonth(), date.getDate(),
    date.getHours(), date.getMinutes(), date.getSeconds(),
  );
  return localTimeAsUtc / 86400000 + 25569;
}

function reportRows(report) {
  const limit = Number(report.limit);
  const readings = report.readings.map(reading => ({
    at: Number(reading.at),
    zone: String(reading.zone),
    temp: Number(reading.temp),
    state: reading.temp >= limit ? "ALERTA" : "NORMAL",
    note: String(reading.note || ""),
  }));
  const alerts = readings.filter(reading => reading.temp >= limit).length;
  const average = readings.length
    ? readings.reduce((sum, reading) => sum + reading.temp, 0) / readings.length
    : null;
  const zones = report.zones.map(zone => {
    const items = readings.filter(reading => reading.zone === zone);
    const ordered = items.slice().sort((first, second) => second.at - first.at);
    const zoneAlerts = items.filter(reading => reading.temp >= limit).length;
    return {
      name: zone,
      count: items.length,
      average: items.length
        ? items.reduce((sum, reading) => sum + reading.temp, 0) / items.length
        : null,
      minimum: items.length
        ? items.reduce((value, reading) => Math.min(value, reading.temp), Infinity)
        : null,
      maximum: items.length
        ? items.reduce((value, reading) => Math.max(value, reading.temp), -Infinity)
        : null,
      alerts: zoneAlerts,
      alertRate: items.length ? zoneAlerts / items.length : 0,
      latestState: ordered.length ? ordered[0].state : "SIN DATOS",
    };
  });
  return {readings, alerts, average, zones};
}

function stylesXml() {
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="3">
<numFmt numFmtId="164" formatCode="0.0 &quot;°C&quot;"/>
<numFmt numFmtId="165" formatCode="0.0%"/>
<numFmt numFmtId="166" formatCode="dd/mm/yyyy hh:mm"/>
</numFmts>
<fonts count="7">
<font><sz val="11"/><name val="Calibri"/><color rgb="FF172B43"/></font>
<font><b/><sz val="19"/><name val="Calibri"/><color rgb="FFFFFFFF"/></font>
<font><i/><sz val="10"/><name val="Calibri"/><color rgb="FFE3F0FC"/></font>
<font><b/><sz val="12"/><name val="Calibri"/><color rgb="FFFFFFFF"/></font>
<font><b/><sz val="11"/><name val="Calibri"/><color rgb="FF172B43"/></font>
<font><b/><sz val="11"/><name val="Calibri"/><color rgb="FFB52E3A"/></font>
<font><b/><sz val="11"/><name val="Calibri"/><color rgb="FF14754F"/></font>
</fonts>
<fills count="9">
<fill><patternFill patternType="none"/></fill>
<fill><patternFill patternType="gray125"/></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FF10263F"/><bgColor indexed="64"/></patternFill></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FF2874E8"/><bgColor indexed="64"/></patternFill></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FFEAF2FF"/><bgColor indexed="64"/></patternFill></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FFE9F8F1"/><bgColor indexed="64"/></patternFill></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FFFFF0EF"/><bgColor indexed="64"/></patternFill></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FFFFF7E5"/><bgColor indexed="64"/></patternFill></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FFFFFFFF"/><bgColor indexed="64"/></patternFill></fill>
</fills>
<borders count="2">
<border><left/><right/><top/><bottom/><diagonal/></border>
<border><left style="thin"><color rgb="FFD9E2EC"/></left><right style="thin"><color rgb="FFD9E2EC"/></right><top style="thin"><color rgb="FFD9E2EC"/></top><bottom style="thin"><color rgb="FFD9E2EC"/></bottom><diagonal/></border>
</borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="15">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0"><alignment vertical="center"/></xf>
<xf numFmtId="0" fontId="2" fillId="2" borderId="0" xfId="0"><alignment vertical="center"/></xf>
<xf numFmtId="0" fontId="3" fillId="3" borderId="0" xfId="0"><alignment vertical="center"/></xf>
<xf numFmtId="0" fontId="3" fillId="2" borderId="1" xfId="0"><alignment vertical="center" horizontal="center" wrapText="1"/></xf>
<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0"><alignment vertical="center" wrapText="1"/></xf>
<xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0"><alignment vertical="center"/></xf>
<xf numFmtId="166" fontId="0" fillId="0" borderId="1" xfId="0"><alignment vertical="center"/></xf>
<xf numFmtId="0" fontId="5" fillId="6" borderId="1" xfId="0"><alignment vertical="center" horizontal="center"/></xf>
<xf numFmtId="0" fontId="6" fillId="5" borderId="1" xfId="0"><alignment vertical="center" horizontal="center"/></xf>
<xf numFmtId="165" fontId="0" fillId="0" borderId="1" xfId="0"><alignment vertical="center"/></xf>
<xf numFmtId="0" fontId="4" fillId="4" borderId="1" xfId="0"><alignment vertical="center" horizontal="center" wrapText="1"/></xf>
<xf numFmtId="0" fontId="3" fillId="3" borderId="1" xfId="0"><alignment vertical="center" horizontal="center"/></xf>
<xf numFmtId="0" fontId="5" fillId="6" borderId="1" xfId="0"><alignment vertical="center" horizontal="center"/></xf>
<xf numFmtId="0" fontId="6" fillId="5" borderId="1" xfId="0"><alignment vertical="center" horizontal="center"/></xf>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>`;
}

function columnDefinitions(widths) {
  return `<cols>${widths.map((width, index) =>
    `<col min="${index + 1}" max="${index + 1}" width="${width}" customWidth="1"/>`
  ).join("")}</cols>`;
}

function worksheetXml({
  rows, dimension, widths, freezeRows = 0, autoFilter, merges = [],
  drawing = false, alertRateRange = "", printLayout = false,
}) {
  const pane = freezeRows
    ? `<pane ySplit="${freezeRows}" topLeftCell="A${freezeRows + 1}" activePane="bottomLeft" state="frozen"/><selection pane="bottomLeft" activeCell="A${freezeRows + 1}" sqref="A${freezeRows + 1}"/>`
    : `<selection activeCell="A1" sqref="A1"/>`;
  const filterXml = autoFilter ? `<autoFilter ref="${autoFilter}"/>` : "";
  const mergeXml = merges.length
    ? `<mergeCells count="${merges.length}">${merges.map(ref => `<mergeCell ref="${ref}"/>`).join("")}</mergeCells>`
    : "";
  const alertRateXml = alertRateRange
    ? `<conditionalFormatting sqref="${alertRateRange}"><cfRule type="dataBar" priority="1"><dataBar showValue="1"><cfvo type="min"/><cfvo type="max"/><color rgb="FF16845D"/></dataBar></cfRule></conditionalFormatting>`
    : "";
  const sheetPropertiesXml = printLayout
    ? `<sheetPr><pageSetUpPr fitToPage="1" autoPageBreaks="0"/></sheetPr>`
    : "";
  const printLayoutXml = printLayout
    ? `<printOptions horizontalCentered="1"/><pageMargins left="0.25" right="0.25" top="0.45" bottom="0.45" header="0.2" footer="0.2"/><pageSetup orientation="landscape" paperSize="9" fitToWidth="1" fitToHeight="0"/>`
    : "";
  const drawingXml = drawing ? `<drawing r:id="rId1"/>` : "";
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
${sheetPropertiesXml}
<dimension ref="${dimension}"/>
<sheetViews><sheetView workbookViewId="0">${pane}</sheetView></sheetViews>
<sheetFormatPr defaultRowHeight="20"/>
${columnDefinitions(widths)}
<sheetData>${rows.join("")}</sheetData>
${filterXml}${mergeXml}${alertRateXml}${printLayoutXml}${drawingXml}
</worksheet>`;
}

function summarySheet(report, data) {
  const {readings, alerts, average, zones} = data;
  const normal = readings.length - alerts;
  const rows = [];
  for (let row = 1; row <= 4; row++) rows.push(`<row r="${row}" ht="48" customHeight="1"/>`);
  rows.push(rowXml(6, [{column:1, value:"PANORAMA GENERAL", style:3}], 26));
  rows.push(rowXml(7, [
    {column:1, value:"LECTURAS", style:11},
    {column:2, value:readings.length, style:12},
    {column:3, value:"ALERTAS", style:11},
    {column:4, value:alerts, style:13},
    {column:5, value:"NORMALES", style:11},
    {column:6, value:normal, style:14},
    {column:7, value:"PROMEDIO", style:11},
    {column:8, value:average, style:6},
  ], 32));
  rows.push(rowXml(10, [{column:1, value:"ANÁLISIS POR ZONA", style:3}], 26));
  const headings = [
    "Zona", "Muestras", "Promedio", "Mínima", "Máxima",
    "Alertas", "Alertas %", "Último estado",
  ];
  rows.push(rowXml(11, headings.map((value, index) => ({
    column:index + 1, value, style:4,
  })), 30));
  zones.forEach((zone, index) => {
    const rowNumber = index + 12;
    const stateStyle = zone.latestState === "ALERTA" ? 8 : zone.count ? 9 : 5;
    rows.push(rowXml(rowNumber, [
      {column:1, value:zone.name, style:5},
      {column:2, value:zone.count, style:5},
      {column:3, value:zone.average, style:6},
      {column:4, value:zone.minimum, style:6},
      {column:5, value:zone.maximum, style:6},
      {column:6, value:zone.alerts, style:stateStyle},
      {column:7, value:zone.alertRate, style:10},
      {column:8, value:zone.latestState, style:stateStyle},
    ], 25));
  });
  rows.push(rowXml(16, [{column:1, value:"CONTEXTO DEL INFORME", style:3}], 26));
  rows.push(rowXml(17, [
    {column:1, value:"Filtros aplicados", style:11},
    {column:2, value:report.filters || "Todos los registros visibles", style:5},
  ], 29));
  rows.push(rowXml(18, [
    {column:1, value:"Umbral oficial", style:11},
    {column:2, value:report.limit, style:6},
    {column:3, value:"ALERTA desde el umbral (incluido)", style:5},
  ], 26));
  rows.push(rowXml(19, [
    {column:1, value:"Generado", style:11},
    {column:2, value:report.generatedAt, style:5},
  ], 26));
  const alertRateRange = zones.length ? `G12:G${11 + zones.length}` : "";
  return worksheetXml({
    rows,
    dimension:"A1:H19",
    widths:[23, 14, 16, 16, 16, 13, 14, 22],
    merges:["A6:H6", "A10:H10", "A16:H16", "B17:H17", "C18:H18", "B19:H19"],
    drawing:true,
    alertRateRange,
    printLayout:true,
  });
}

function detailSheet(report, data) {
  const rows = [
    rowXml(1, [{column:1, value:"DETALLE DE LECTURAS", style:1}], 34),
    rowXml(2, [{
      column:1,
      value:`${data.readings.length} registros exportados · Umbral ${report.limit} °C · ${report.generatedAt}`,
      style:2,
    }], 24),
    rowXml(4, [
      "Fecha y hora", "Zona", "Temperatura", "Estado", "Observación",
    ].map((value, index) => ({column:index + 1, value, style:4})), 30),
  ];
  data.readings.forEach((reading, index) => {
    const rowNumber = index + 5;
    rows.push(rowXml(rowNumber, [
      {column:1, value:excelDate(reading.at), style:7},
      {column:2, value:reading.zone, style:5},
      {column:3, value:reading.temp, style:6},
      {column:4, value:reading.state, style:reading.state === "ALERTA" ? 8 : 9},
      {column:5, value:reading.note || "—", style:5},
    ], 24));
  });
  const lastRow = Math.max(4, data.readings.length + 4);
  return worksheetXml({
    rows,
    dimension:`A1:E${lastRow}`,
    widths:[23, 22, 18, 16, 54],
    freezeRows:4,
    autoFilter:`A4:E${lastRow}`,
    merges:["A1:E1", "A2:E2"],
    printLayout:true,
  });
}

function drawingXml() {
  const width = 11430000;
  const height = 2333625;
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<xdr:oneCellAnchor>
<xdr:from><xdr:col>0</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>0</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from>
<xdr:ext cx="${width}" cy="${height}"/>
<xdr:pic>
<xdr:nvPicPr><xdr:cNvPr id="1" name="Portada del informe"/><xdr:cNvPicPr><a:picLocks noChangeAspect="1"/></xdr:cNvPicPr></xdr:nvPicPr>
<xdr:blipFill><a:blip r:embed="rId1"/><a:stretch><a:fillRect/></a:stretch></xdr:blipFill>
<xdr:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="${width}" cy="${height}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></xdr:spPr>
</xdr:pic>
<xdr:clientData/>
</xdr:oneCellAnchor>
</xdr:wsDr>`;
}

function contentTypesXml() {
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Default Extension="png" ContentType="image/png"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/drawings/drawing1.xml" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/>
</Types>`;
}

function workbookFiles(report) {
  const data = reportRows(report);
  const sheets = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<bookViews><workbookView/></bookViews>
<sheets><sheet name="Resumen" sheetId="1" r:id="rId1"/><sheet name="Lecturas" sheetId="2" r:id="rId2"/></sheets>
</workbook>`;
  const files = [
    ["[Content_Types].xml", contentTypesXml()],
    ["_rels/.rels", `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>`],
    ["xl/workbook.xml", sheets],
    ["xl/_rels/workbook.xml.rels", `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>
<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>`],
    ["xl/styles.xml", stylesXml()],
    ["xl/worksheets/sheet1.xml", summarySheet(report, data)],
    ["xl/worksheets/sheet2.xml", detailSheet(report, data)],
    ["xl/worksheets/_rels/sheet1.xml.rels", `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing" Target="../drawings/drawing1.xml"/>
</Relationships>`],
    ["xl/drawings/drawing1.xml", drawingXml()],
    ["xl/drawings/_rels/drawing1.xml.rels", `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/cover.png"/>
</Relationships>`],
    ["xl/media/cover.png", report.coverImage],
  ];
  return files;
}

const crcTable = (() => {
  const table = new Uint32Array(256);
  for (let index = 0; index < 256; index++) {
    let value = index;
    for (let bit = 0; bit < 8; bit++) {
      value = value & 1 ? 0xEDB88320 ^ (value >>> 1) : value >>> 1;
    }
    table[index] = value >>> 0;
  }
  return table;
})();

function crc32(bytes) {
  let crc = 0xFFFFFFFF;
  for (const byte of bytes) crc = (crc >>> 8) ^ crcTable[(crc ^ byte) & 0xFF];
  return (crc ^ 0xFFFFFFFF) >>> 0;
}

function zipStore(files) {
  const localParts = [];
  const centralParts = [];
  let localOffset = 0;
  let centralSize = 0;

  for (const [path, content] of files) {
    const filename = textEncoder.encode(path);
    const data = typeof content === "string" ? textEncoder.encode(content) : content;
    if (!(data instanceof Uint8Array)) throw new TypeError(`Invalid content for ${path}.`);
    const checksum = crc32(data);
    const local = new Uint8Array(30 + filename.length);
    const localView = new DataView(local.buffer);
    localView.setUint32(0, 0x04034B50, true);
    localView.setUint16(4, 20, true);
    localView.setUint16(6, 0x0800, true);
    localView.setUint16(8, 0, true);
    localView.setUint16(10, 0, true);
    localView.setUint16(12, 0x21, true);
    localView.setUint32(14, checksum, true);
    localView.setUint32(18, data.length, true);
    localView.setUint32(22, data.length, true);
    localView.setUint16(26, filename.length, true);
    localView.setUint16(28, 0, true);
    local.set(filename, 30);
    localParts.push(local, data);
    localOffset += local.length + data.length;

    const central = new Uint8Array(46 + filename.length);
    const centralView = new DataView(central.buffer);
    centralView.setUint32(0, 0x02014B50, true);
    centralView.setUint16(4, 20, true);
    centralView.setUint16(6, 20, true);
    centralView.setUint16(8, 0x0800, true);
    centralView.setUint16(10, 0, true);
    centralView.setUint16(12, 0, true);
    centralView.setUint16(14, 0x21, true);
    centralView.setUint32(16, checksum, true);
    centralView.setUint32(20, data.length, true);
    centralView.setUint32(24, data.length, true);
    centralView.setUint16(28, filename.length, true);
    centralView.setUint16(30, 0, true);
    centralView.setUint16(32, 0, true);
    centralView.setUint16(34, 0, true);
    centralView.setUint16(36, 0, true);
    centralView.setUint32(38, 0, true);
    centralView.setUint32(42, localOffset - local.length - data.length, true);
    central.set(filename, 46);
    centralParts.push(central);
    centralSize += central.length;
  }

  const end = new Uint8Array(22);
  const endView = new DataView(end.buffer);
  endView.setUint32(0, 0x06054B50, true);
  endView.setUint16(4, 0, true);
  endView.setUint16(6, 0, true);
  endView.setUint16(8, files.length, true);
  endView.setUint16(10, files.length, true);
  endView.setUint32(12, centralSize, true);
  endView.setUint32(16, localOffset, true);
  endView.setUint16(20, 0, true);
  return new Blob([...localParts, ...centralParts, end], {type:XLSX_MIME});
}

function buildXlsx(report) {
  if (!report || !Array.isArray(report.readings) || !Array.isArray(report.zones)) {
    throw new TypeError("El informe requiere lecturas y zonas.");
  }
  if (!(report.coverImage instanceof Uint8Array) || report.coverImage.length < 8) {
    throw new TypeError("Falta la imagen de portada PNG.");
  }
  return zipStore(workbookFiles(report));
}

const api = {buildXlsx, xmlEscape, XLSX_MIME};
if (typeof module !== "undefined" && module.exports) module.exports = api;
if (typeof window !== "undefined") window.TemperatureExcel = api;
