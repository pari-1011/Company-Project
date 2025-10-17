const categories = {
  Food: ['swiggy', 'zomato', 'restaurant', 'cafe', 'dominos'],
  Travel: ['uber', 'ola', 'train', 'flight', 'indigo', 'rail'],
  Shopping: ['amazon', 'flipkart', 'myntra', 'paytm mall'],
  Bills: ['electricity', 'bill', 'recharge', 'phone', 'bharti'],
  Salary: ['salary', 'payroll', 'credited by']
};

function classify(description = '') {
  const desc = description.toLowerCase();
  for (const [cat, words] of Object.entries(categories)) {
    if (words.some(w => desc.includes(w))) return cat;
  }
  return 'Others';
}

module.exports = classify;
