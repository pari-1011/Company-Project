const express = require('express');
const router = express.Router();
const fs = require('fs');
const path = require('path');
const extractPDF = require('../../services/pdfExtractor');
const { getTransactions, saveTransactions } = require('../../services/databaseService');

function parseDateFlexible(s) {
  if (!s) return null;
  const str = String(s).trim();
  let m = str.match(/^([0-9]{4})[-/.]([0-9]{1,2})[-/.]([0-9]{1,2})$/);
  if (m) return new Date(Date.UTC(+m[1], +m[2]-1, +m[3]));
  m = str.match(/^([0-9]{1,2})[\/-]([0-9]{1,2})[\/-]([0-9]{2,4})$/);
  if (m) return new Date(Date.UTC(+m[3].padStart ? ('20'+m[3]).slice(-4) : +m[3], +m[2]-1, +m[1]));
  const dt = new Date(str);
  return isNaN(+dt) ? null : dt;
}

router.get('/', async (req, res) => {
  const { userId, category, month, start, end } = req.query;
  const filter = {};
  if (userId) filter.userId = userId;
  if (category) filter.category = category;

  let data = await getTransactions(filter);

  // Date filtering in-memory (stored dates may be strings)
  let from = null, to = null;
  if (month) {
    const [y, m] = month.split('-').map(v => parseInt(v, 10));
    if (!isNaN(y) && !isNaN(m)) {
      from = new Date(Date.UTC(y, m - 1, 1));
      to = new Date(Date.UTC(y, m, 1));
    }
  }
  if (start) from = parseDateFlexible(start) || from;
  if (end) {
    const e = parseDateFlexible(end);
    if (e) to = new Date(e.getTime() + 24*60*60*1000);
  }
  if (from || to) {
    data = data.filter(t => {
      const d = parseDateFlexible(t.date);
      if (!d) return false;
      if (from && d < from) return false;
      if (to && d >= to) return false;
      return true;
    });
  }

  res.json({ count: data.length, transactions: data });
});

router.get('/summary', async (req, res) => {
  const { userId, start, end } = req.query;
  if (!userId) return res.status(400).json({ error: 'userId is required' });
  let data = await getTransactions({ userId });
  let from = start ? parseDateFlexible(start) : null;
  let to = end ? parseDateFlexible(end) : null;
  if (to) to = new Date(to.getTime() + 24*60*60*1000);
  if (from || to) {
    data = data.filter(t => {
      const d = parseDateFlexible(t.date);
      if (!d) return false;
      if (from && d < from) return false;
      if (to && d >= to) return false;
      return true;
    });
  }
  const totals = data.reduce((acc, t) => {
    const amt = Number(t.amount) || 0;
    if ((t.type || '').toLowerCase() === 'credit' || amt > 0) acc.totalCredit += Math.abs(amt);
    else acc.totalDebit += Math.abs(amt);
    return acc;
  }, { totalCredit: 0, totalDebit: 0 });
  const net = totals.totalCredit - totals.totalDebit;
  res.json({ ...totals, net });
});

router.post('/ingest', async (req, res) => {
  try {
    const { pdfPath, userId } = req.body || {};
    if (!pdfPath || !userId) return res.status(400).json({ error: 'pdfPath and userId are required' });
    const transactions = await extractPDF(pdfPath, userId);
    await saveTransactions(transactions);
    const outDir = path.join('extracted');
    fs.mkdirSync(outDir, { recursive: true });
    fs.writeFileSync(path.join(outDir, 'transactions.json'), JSON.stringify(transactions, null, 2));
    res.json({ inserted: transactions.length, sample: transactions.slice(0,5) });
  } catch (err) {
    console.error(err);
    res.status(500).json({ error: 'Extraction failed' });
  }
});

module.exports = router;
