const assert = require("node:assert/strict");
const test = require("node:test");
const { discountPrice } = require("../src/cart");

test("discount uses a percentage", () => {
  assert.equal(discountPrice(200, 25), 150);
});
