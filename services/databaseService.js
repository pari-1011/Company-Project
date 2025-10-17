const connectDB = require('../config/dbConfig');

async function saveTransactions(transactions) {
  const db = await connectDB();
  const collection = db.collection('transactions');

  for (const txn of transactions) {
    await collection.updateOne({ id: txn.id }, { $set: txn }, { upsert: true });
  }
  console.log(`💾 Saved ${transactions.length} transactions`);
}

async function getTransactions(query = {}) {
  const db = await connectDB();
  const collection = db.collection('transactions');
  return collection.find(query).toArray();
}

async function getSummary(userId) {
  const db = await connectDB();
  const collection = db.collection('transactions');

  const pipeline = [
    { $match: { userId } },
    { $group: { _id: '$category', total: { $sum: '$amount' } } }
  ];

  return collection.aggregate(pipeline).toArray();
}

module.exports = { saveTransactions, getTransactions, getSummary };
