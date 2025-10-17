const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const classify = require('./categoryClassifier');

function parseDateFlexible(input) {
  if (!input) return null;
  const s = String(input).trim();
  let m = s.match(/^([0-9]{4})[-/.]([0-9]{1,2})[-/.]([0-9]{1,2})$/);
  if (m) return new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
  m = s.match(/^([0-9]{1,2})[\-/]([0-9]{1,2})[\-/]([0-9]{2,4})$/);
  if (m) {
    const d = +m[1], mo = +m[2], y = +('' + m[3]).padStart(4, '20');
    return new Date(Date.UTC(y, mo - 1, d));
  }
  const dt = new Date(s);
  return isNaN(+dt) ? null : dt;
}

function toYMD(d) {
  const y = d.getUTCFullYear();
  const m = String(d.getUTCMonth() + 1).padStart(2, '0');
  const day = String(d.getUTCDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function normalizeAmount(x) {
  if (x === null || x === undefined) return null;
  let s = String(x).replace(/[\s,]/g, '').replace(/([a-zA-Z$€£₹])/g, '');
  let negative = false;
  if (/^\(.*\)$/.test(s)) { negative = true; s = s.slice(1, -1); }
  if (s.startsWith('-')) { negative = true; s = s.slice(1); }
  const n = parseFloat(s);
  if (isNaN(n)) return null;
  return negative ? -n : n;
}

function toFixed2(n) {
  const num = Number(n);
  if (!isFinite(num)) return null;
  return Math.round(num * 100) / 100;
}

async function runPython(pdfPath, outPath) {
  const py = process.env.PYTHON || 'python';
  const script = path.join(process.cwd(), 'python', 'extract_pdf.py');
  return new Promise((resolve, reject) => {
    const proc = spawn(py, ['-u', script, '--pdf', pdfPath, '--out', outPath], { stdio: ['ignore', 'pipe', 'pipe'] });
    let stderr = '';
    proc.stderr.on('data', d => { stderr += d.toString(); });
    proc.on('close', code => {
      if (code === 0) resolve();
      else reject(new Error(`Python exited ${code}: ${stderr}`));
    });
  });
}

async function extractPDF(filePath, userId = 'user1') {
  const outDir = path.join(process.cwd(), 'extracted');
  fs.mkdirSync(outDir, { recursive: true });
  const tmpOut = path.join(outDir, 'transactions_raw.json');
  const pdfAbs = path.resolve(filePath);
  await runPython(pdfAbs, tmpOut);
  let items = [];
  try { items = JSON.parse(fs.readFileSync(tmpOut, 'utf-8')); } catch { items = []; }

  const txns = [];
  const seen = new Set();
  for (const it of items) {
    const dateOriginal = String(it.date || it.txnDate || it.postedDate || '').trim();
    const d = parseDateFlexible(dateOriginal);
    if (!d) continue;
    const ymd = toYMD(d);
    const description = String(it.description || it.narration || it.details || '').trim();

    // Prefer separate debit/credit fields to preserve sign
    const debitVal = it.debit != null ? normalizeAmount(it.debit) : null;
    const creditVal = it.credit != null ? normalizeAmount(it.credit) : null;
    const debitOriginal = it.debit_raw != null ? String(it.debit_raw) : (it.debit != null ? String(it.debit) : null);
    const creditOriginal = it.credit_raw != null ? String(it.credit_raw) : (it.credit != null ? String(it.credit) : null);
    const balanceOriginal = it.balance_raw != null ? String(it.balance_raw) : (it.balance != null ? String(it.balance) : null);
    const amountRawField = it.amount_raw != null ? String(it.amount_raw) : (it.amount != null ? String(it.amount) : null);

    let amountSigned = null;
    let amountOriginal = null;
    if (debitVal != null && (creditVal == null || Math.abs(debitVal) > 0)) {
      amountSigned = -Math.abs(debitVal);
      amountOriginal = debitOriginal;
    } else if (creditVal != null) {
      amountSigned = Math.abs(creditVal);
      amountOriginal = creditOriginal;
    } else {
      const a = normalizeAmount(it.amount);
      if (a == null) continue;
      amountSigned = a;
      amountOriginal = amountRawField;
    }

    let type = (it.type || '').toLowerCase();
    let txType = type.includes('credit') || type === 'cr' ? 'Credit' : type.includes('debit') || type === 'dr' ? 'Debit' : (amountSigned >= 0 ? 'Credit' : 'Debit');

    const amount = toFixed2(amountSigned);
    if (amount == null) continue;

    const category = classify(description) || 'Uncategorized';
    const id = crypto.createHash('sha1').update(`${userId}|${ymd}|${description.toLowerCase()}|${amount.toFixed(2)}`).digest('hex');
    const key = `${ymd}|${description.toLowerCase()}|${amount.toFixed(2)}`;
    if (seen.has(key)) continue;
    seen.add(key);
    txns.push({ id, userId, date: ymd, dateOriginal, description, amount, amountOriginal, debit: debitVal != null ? Math.abs(debitVal) : null, credit: creditVal != null ? Math.abs(creditVal) : null, debitOriginal, creditOriginal, balance: it.balance ?? undefined, balanceOriginal, type: txType, category });
  }
  return txns;
}

module.exports = extractPDF;
