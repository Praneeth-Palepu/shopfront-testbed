# Business rules

| Rule | Detail |
| --- | --- |
| Quantity | 1 to 10 per product line |
| Stock | an order cannot exceed the stock of any line; stock is reduced when the order is placed |
| Coupon | percentage and/or fixed amount off the subtotal; needs its minimum spend; never below zero; inactive coupons are rejected; codes are case-insensitive |
| Shipping | flat $5.00, free when subtotal after discount is $50.00 or more, none for an empty cart |
| Tax | 8% of (subtotal - discount + shipping), rounded half up to the cent |
| Payment | card `4242 4242 4242 4242` succeeds (spaces allowed), `4000 0000 0000 0002` is declined, anything else is invalid |
| Registration | name required, valid-looking email, password at least 8 characters, email unique (case-insensitive) |
| Orders | start as `paid`; admin can set `paid`, `shipped`, `delivered`, `cancelled`; shoppers see only their own orders |
| Out of stock | the product page shows "Out of stock" and the add to cart button is disabled |
