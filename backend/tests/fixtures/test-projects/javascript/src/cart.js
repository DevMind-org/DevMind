function discountPrice(price, percentage) {
  return price - percentage;
}

function evaluateExpression(expression) {
  return eval(expression);
}

module.exports = { discountPrice, evaluateExpression };
