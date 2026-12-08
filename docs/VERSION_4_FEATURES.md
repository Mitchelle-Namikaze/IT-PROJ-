# Borteh_001 Desktop 4.0.0 — Feature and Integration Notes

## Brand system
The user-provided Borteh storefront reference guides the champagne, porcelain, blush, berry/plum and teal palette. Glass panels remain translucent with a 3-second splash. Product thumbnails use fixed square containers and contain-fit so the full product image is visible without stretching or cropping.

## Sign out
A visible Sign out control is present in the top bar as well as the account area. It confirms before ending the current local session.

## Suppliers and purchase orders
Owner and Manager can maintain supplier records, create draft purchase orders and mark goods as received. Draft orders do not change inventory. Receiving a purchase order increases stock and creates stock movement records. Supplier outstanding balances are calculated from received purchase orders less recorded initial payments.

## Google Maps
Settings accepts a Google Maps JavaScript API key. The rider location page loads Google Maps and plots the latest coordinates saved in the local database. Use a key restricted to the Maps JavaScript API. Google Maps Platform requires an API key and billing for standard production use; Google's demo key is for prototyping only.

## Live tracking limitation
This is a single-PC local desktop application. The map can show latest check-ins from riders who submit coordinates to this database, but it cannot receive continuous remote GPS updates from riders' phones while they are away from the PC. Genuine remote live tracking requires a secure hosted sync API/realtime service and a rider mobile companion (with user consent, background-location permissions, and connectivity). This release does not claim continuous remote GPS.

## Accounting scope
The system provides sales, receipts, payment balances, expenses, supplier purchase orders and operational reports. It is not a complete double-entry accounting system and does not yet provide bank feeds, statutory tax filing, automated reconciliation or payment gateway settlement.
