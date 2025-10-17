const crypto = require('crypto');
const classify = require('./categoryClassifier');

function parseTransaction(lines, userId) {
  const transactions = [];

  const regex = /^(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\s+(.+?)\s+(-?\d+[.,]?\d*)$/;

  for (const line of lines) {
    const match = regex.exec(line);
    if (match) {
      const [_, date, description, amountStr] = match;
      const amount = parseFloat(amountStr.replace(/,/g, ''));
      const id = crypto
        .createHash('sha1')
        .update(`${userId}|${date}|${description}|${amount}`)
        .digest('hex');

      transactions.push({
        id,
        userId,
        date,
        description: description.trim(),
        amount,
        type: amount > 0 ? 'Credit' : 'Debit',
        category: classify(description)
      });
    }
  }
  return transactions;
}

module.exports = parseTransaction;
