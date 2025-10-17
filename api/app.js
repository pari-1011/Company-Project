const express = require('express');
const cors = require('cors');
const path = require('path');
const fs = require('fs');
const multer = require('multer');
const transactionsRoute = require('./routes/transactions');
const extractPDF = require('../services/pdfExtractor');
const { saveTransactions } = require('../services/databaseService');

const app = express();
app.use(cors());
app.use(express.json());

// Static UI
app.use(express.static(path.join(process.cwd(), 'public')));
app.get('/', (_req, res) => res.sendFile(path.join(process.cwd(), 'public', 'index.html')));

app.get('/health', (_req, res) => res.json({ ok: true }));
app.use('/transactions', transactionsRoute);

// File upload endpoint for UI
const upload = multer({ dest: path.join(process.cwd(), 'uploads') });
app.post('/transactions/upload', upload.single('pdf'), async (req, res) => {
  try {
    const userId = (req.body && req.body.userId) || 'U1';
    if (!req.file) return res.status(400).json({ error: 'pdf file is required' });
    const pdfPath = req.file.path;
    const txns = await extractPDF(pdfPath, userId);
    await saveTransactions(txns);
    try { fs.unlinkSync(pdfPath); } catch {}
    return res.json({ inserted: txns.length, sample: txns.slice(0, 10) });
  } catch (e) {
    console.error(e);
    return res.status(500).json({ error: 'Upload/ingest failed', detail: String(e.message || e) });
  }
});

const PORT = process.env.PORT || 3000;
app.listen(PORT, () => console.log(`Server running on port ${PORT}`));
