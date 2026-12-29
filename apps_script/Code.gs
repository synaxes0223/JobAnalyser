// Job Analyser — Google Apps Script Web App
// Deploy as: Execute as "Me", Who has access "Anyone"
// After deploy, paste the /exec URL into APPS_SCRIPT_URL in your .env

function doPost(e) {
  try {
    var payload = JSON.parse(e.postData.contents);
    var ss = SpreadsheetApp.getActiveSpreadsheet();

    switch (payload.action) {
      case "read_sheet":            return readSheet(ss, payload.sheet);
      case "append_rows":           return appendRows(ss, payload.sheet, payload.rows);
      case "overwrite_sheet":       return overwriteSheet(ss, payload.sheet, payload.headers, payload.rows);
      case "update_cell_by_job_id": return updateCellByJobId(ss, payload.sheet, payload.job_id, payload.col, payload.value);
      case "purge_old_rows":        return purgeOldRows(ss, payload.sheet, payload.date_col, payload.cutoff_days || 180);
      case "delete_rows_by_job_ids":  return deleteRowsByJobIds(ss, payload.sheet, payload.job_ids);
      case "batch_update_status":     return batchUpdateStatus(ss, payload.sheet, payload.job_ids, payload.col, payload.value);
      default:                        return jsonResponse({ error: "Unknown action: " + payload.action });
    }
  } catch (err) {
    return jsonResponse({ error: err.toString() });
  }
}

function jsonResponse(data) {
  var output = ContentService.createTextOutput(JSON.stringify(data));
  output.setMimeType(ContentService.MimeType.JSON);
  return output;
}

// ── read_sheet ────────────────────────────────────────────────────────────────
function readSheet(ss, sheetName) {
  var sheet = ss.getSheetByName(sheetName);
  if (!sheet) return jsonResponse({ error: "Sheet not found: " + sheetName });

  var data = sheet.getDataRange().getValues();
  if (data.length < 2) return jsonResponse([]);

  var headers = data[0];
  var records = [];
  for (var i = 1; i < data.length; i++) {
    var record = {};
    for (var j = 0; j < headers.length; j++) {
      record[String(headers[j])] = data[i][j];
    }
    records.push(record);
  }
  return jsonResponse(records);
}

// ── append_rows ───────────────────────────────────────────────────────────────
function appendRows(ss, sheetName, rows) {
  var sheet = ss.getSheetByName(sheetName);
  if (!sheet) return jsonResponse({ error: "Sheet not found: " + sheetName });

  if (rows && rows.length > 0) {
    var lastRow = sheet.getLastRow();
    var needed = lastRow + rows.length;
    if (needed > sheet.getMaxRows()) {
      sheet.insertRowsAfter(sheet.getMaxRows(), needed - sheet.getMaxRows() + 1000);
    }
    sheet.getRange(lastRow + 1, 1, rows.length, rows[0].length).setValues(rows);
  }
  return jsonResponse({ ok: true, appended: rows ? rows.length : 0 });
}

// ── overwrite_sheet ───────────────────────────────────────────────────────────
function overwriteSheet(ss, sheetName, headers, rows) {
  var sheet = ss.getSheetByName(sheetName);
  if (!sheet) return jsonResponse({ error: "Sheet not found: " + sheetName });

  sheet.clearContents();
  var needed = 1 + (rows ? rows.length : 0);
  if (needed > sheet.getMaxRows()) {
    sheet.insertRowsAfter(sheet.getMaxRows(), needed - sheet.getMaxRows() + 1000);
  }
  sheet.getRange(1, 1, 1, headers.length).setValues([headers]);
  if (rows && rows.length > 0) {
    sheet.getRange(2, 1, rows.length, rows[0].length).setValues(rows);
  }
  return jsonResponse({ ok: true });
}

// ── update_cell_by_job_id ─────────────────────────────────────────────────────
function updateCellByJobId(ss, sheetName, jobId, colName, value) {
  var sheet = ss.getSheetByName(sheetName);
  if (!sheet) return jsonResponse({ ok: true, updated: 0 });

  var data = sheet.getDataRange().getValues();
  if (data.length < 2) return jsonResponse({ ok: true, updated: 0 });

  var headers = data[0];
  var jobIdCol = headers.indexOf("job_id");
  var targetCol = headers.indexOf(colName);
  if (jobIdCol === -1 || targetCol === -1) return jsonResponse({ ok: true, updated: 0 });

  var updated = 0;
  for (var i = 1; i < data.length; i++) {
    if (String(data[i][jobIdCol]) === String(jobId)) {
      sheet.getRange(i + 1, targetCol + 1).setValue(value);
      updated++;
    }
  }
  return jsonResponse({ ok: true, updated: updated });
}

// ── purge_old_rows ────────────────────────────────────────────────────────────
function purgeOldRows(ss, sheetName, dateCol, cutoffDays) {
  var sheet = ss.getSheetByName(sheetName);
  if (!sheet) return jsonResponse({ purgedIds: [] });

  var data = sheet.getDataRange().getValues();
  if (data.length < 2) return jsonResponse({ purgedIds: [] });

  var headers = data[0];
  var dateColIdx = headers.indexOf(dateCol);
  var jobIdColIdx = headers.indexOf("job_id");
  if (dateColIdx === -1) return jsonResponse({ purgedIds: [] });

  var cutoff = new Date();
  cutoff.setDate(cutoff.getDate() - cutoffDays);

  var purgedIds = [];
  // Iterate in reverse so row deletion doesn't shift indices
  for (var i = data.length - 1; i >= 1; i--) {
    var cellDate = new Date(data[i][dateColIdx]);
    if (!isNaN(cellDate) && cellDate < cutoff) {
      if (jobIdColIdx !== -1) purgedIds.push(String(data[i][jobIdColIdx]));
      sheet.deleteRow(i + 1);
    }
  }
  return jsonResponse({ purgedIds: purgedIds });
}

// ── delete_rows_by_job_ids ────────────────────────────────────────────────────
function deleteRowsByJobIds(ss, sheetName, jobIds) {
  var sheet = ss.getSheetByName(sheetName);
  if (!sheet) return jsonResponse({ deleted: 0 });

  var data = sheet.getDataRange().getValues();
  if (data.length < 2) return jsonResponse({ deleted: 0 });

  var headers = data[0];
  var jobIdColIdx = headers.indexOf("job_id");
  if (jobIdColIdx === -1) return jsonResponse({ deleted: 0 });

  var jobIdSet = {};
  for (var i = 0; i < jobIds.length; i++) jobIdSet[String(jobIds[i])] = true;

  var deleted = 0;
  for (var i = data.length - 1; i >= 1; i--) {
    if (jobIdSet[String(data[i][jobIdColIdx])]) {
      sheet.deleteRow(i + 1);
      deleted++;
    }
  }
  return jsonResponse({ deleted: deleted });
}

// ── batch_update_status ───────────────────────────────────────────────────────
function batchUpdateStatus(ss, sheetName, jobIds, colName, value) {
  var sheet = ss.getSheetByName(sheetName);
  if (!sheet) return jsonResponse({ ok: true, updated: 0 });

  var data = sheet.getDataRange().getValues();
  if (data.length < 2) return jsonResponse({ ok: true, updated: 0 });

  var headers = data[0];
  var jobIdCol = headers.indexOf("job_id");
  var targetCol = headers.indexOf(colName);
  if (jobIdCol === -1 || targetCol === -1) return jsonResponse({ ok: true, updated: 0 });

  var jobIdSet = {};
  for (var i = 0; i < jobIds.length; i++) jobIdSet[String(jobIds[i])] = true;

  // Update in memory, then write entire column in one setValues call
  var updated = 0;
  for (var i = 1; i < data.length; i++) {
    if (jobIdSet[String(data[i][jobIdCol])]) {
      data[i][targetCol] = value;
      updated++;
    }
  }

  var colValues = data.slice(1).map(function(row) { return [row[targetCol]]; });
  sheet.getRange(2, targetCol + 1, colValues.length, 1).setValues(colValues);
  return jsonResponse({ ok: true, updated: updated });
}
