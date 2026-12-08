# Borteh_001 Desktop Business Suite — Version 4.3.0

Borteh_001 is a local-first Windows desktop application for the perfume, jewellery and lifestyle-products business. It uses **Python + pywebview + SQLite**, with a dedicated HTML/CSS/JavaScript interface rendered inside a native desktop window. It is not a browser-hosted website.

## Visual direction

The UI is based on the supplied Borteh_001 luxury storefront reference: frosted blush-glass panels, champagne highlights, a rich plum/berry dark theme, a soft porcelain/blush light theme, serif display headings and the supplied perfume-display photograph on the dashboard. A branded splash screen is designed for three seconds including its fade-out. The interface supports reduced-motion preferences.

Image frames are standardised: square product cards and table thumbnails use contain-fit to preserve product packaging; profile pictures use a square/circular crop; upload previews use fixed dimensions to avoid stretching and layout shifts.

## Version 4.3.0 additions

- Business finance workspace: invoices and receipts, quotations, quotation-to-sale conversion, customer credit/receivables, returns and refunds, supplier payment ledger, and management profit/cash-flow summary.
- Refunds are included in cash outflow. Cost of goods sold is reversed for returned items that are put back into available stock.
- A4 print styling for invoices/quotations (the desktop print dialog can save as PDF).
- Refined top-bar account block: stable profile avatar, readable full name/role and always-visible sign-out action.
- Fixed-size product and profile image frames, preview areas, and consistent catalogue cards.
- Updated test contracts for account layout, image sizing, financial modules and print styling.

## Functional modules

- Dashboard and business overview
- Inventory catalogue, product images, variants, barcode/SKU fields, stock counts, stock adjustments and low-stock alerts
- POS, retail/wholesale prices, discounts, payments and sales history
- Customer directory, customer orders, order status and delivery assignment
- Rider location check-ins and Google Maps view of the latest reported coordinates
- Invoices, quotations and printable documents
- Customer balances and subsequent payment collection
- Sales returns/refunds, including optional stock restocking
- Suppliers, purchase orders, goods receipt and supplier payment ledger
- Expenses, profit/cash-flow summary and operational reports
- Owner-controlled user provisioning, role permissions, profile photo and password updates
- Light/dark themes, application settings, CSV exports and database backups

## User roles

- **Owner:** full business and administration access; creates or disables staff accounts.
- **Manager:** business operations and finance access, but not user-account administration.
- **Sales Staff:** product lookup, POS, sales, orders, customers, invoices, quotations and customer balances.
- **Delivery Rider:** assigned orders, delivery status and location-sharing/check-in functions.

Staff cannot self-register. The first launch creates one Owner account; subsequent accounts are created by the Owner from User Access.

## Accounting scope and limitations

The finance screen is a **management summary**, not a certified double-entry accounting ledger. It estimates gross/net profit using the cost captured on each sale line and recorded operating expenses. It does not yet provide statutory tax returns, full chart-of-accounts double-entry posting, bank reconciliation, depreciation, accrual journals or audit-ready financial statements. The business should validate its accounting needs with its accountant before relying on the summary for formal filings.

Invoices and quotations can be printed or saved to PDF. Customer balances and supplier balances rely on recorded payments against sales/orders/purchase orders. Refunds are limited by the amount paid on the source sale.

## Rider location limitation

The local desktop app can receive rider GPS check-ins from a device and map the latest reported points. **Continuous remote phone tracking is not supplied by this local-only package.** Live tracking from riders' phones requires a separate secure mobile companion and an internet-accessible synchronisation service. The map must not be presented as live when it is showing an old check-in.

## Run on Windows

Requirements:
- Windows 10 or Windows 11, 64-bit
- Python 3.11 or later
- Microsoft Edge WebView2 Runtime (normally present on supported Windows installations)

Steps:
1. Extract the ZIP into a normal writable folder.
2. Double-click `RUN_BORTEH.bat`.
3. On first run, the script creates `.venv` and installs the required packages.
4. Borteh_001 opens in its own desktop window. The startup splash remains three seconds.
5. Create the first Owner account. After that, only the Owner can create employee accounts.

## Build a Windows executable

Run `BUILD_WINDOWS_EXE.bat` on the target Windows computer. The script creates `dist\\Borteh_001\\Borteh_001.exe`. Distribute the **entire** `dist\\Borteh_001` folder because it contains the runtime and assets, not just the EXE.

This environment is Linux and does not create or execute a native Windows binary. The Windows build script must be run on Windows and the resulting package tested on a Windows PC.

## Tests

From the project folder:

```bat
python -m unittest discover -s tests -v
```

or double-click `RUN_TESTS.bat`.

The automated suite covers authentication, role permissions, Owner-controlled staff accounts, profile changes, image validation, themes, rider check-ins, inventory, sales, order stock flow, quotations, supplier settlements, sale returns, refund cash flow and frontend contracts.

## Data location and backups

The SQLite database, uploaded product photos and profile photos are stored in the user's application data directory, separate from the extracted program folder. Use Settings & Backup to create regular backups before upgrading or moving to another PC. Keep a second copy of backups in another safe location.
