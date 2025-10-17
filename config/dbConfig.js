const { MongoClient } = require('mongodb');

const DEFAULT_URI = process.env.MONGODB_URI || 'mongodb://127.0.0.1:27017/financial_extraction';
let client;
let db;

async function connectDB() {
  if (db) return db;
  client = new MongoClient(DEFAULT_URI, { serverSelectionTimeoutMS: 3000 });
  await client.connect();
  // Determine DB name from URI path or env override
  let dbName = process.env.MONGODB_DB || 'financial_extraction';
  try {
    const u = new URL(DEFAULT_URI);
    if (u.pathname && u.pathname !== '/') dbName = u.pathname.slice(1);
  } catch {}
  db = client.db(dbName);
  console.log(`Connected to MongoDB (${dbName})`);
  return db;
}

module.exports = connectDB;
