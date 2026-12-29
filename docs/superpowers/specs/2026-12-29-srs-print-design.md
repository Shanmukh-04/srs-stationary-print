# SRS Stationary: scan, upload, print (design, approved)

**Change after testing:** no prices or payment wording anywhere (page or slip). The shopkeeper works out the money. This replaces the price rules below.

**Later change:** no order slip; only the customer's document prints.

## What and why
A customer scans the shop's QR code, uploads a document on their phone, and it prints on the shop's Canon LBP6030B. The shopkeeper does not check or approve orders. They collect the money at the counter.

## Goals
- Works on the customer's own mobile data, with nothing to install on the phone.
- Prints with no action from the shopkeeper for one-sided jobs.
- The shopkeeper can tell whose printout is whose and how much to collect.

## Not included
- No payment gateway and no payment or release code (the shopkeeper's choice: print immediately).
- No colour or A3. The LBP6030B is a black-and-white laser printer for A4 and smaller.
- No customer accounts and no order-approval screen.

## The customer page
- Upload PDF, Word or photo files.
- Per file: one side or two sides, copies.
- Paper is A4.
- Binding: none, staple or spiral (done by hand).
- Name only (no mobile number).
- Shows page count and price (for Word files, both are worked out at the shop and printed on the slip), then "Send to print" and an order number.
- Heading and QR poster use "SRS Stationary". The layout follows the reference screenshot.

## At the shop
- A Windows computer stays on, online and connected to the printer by USB.
- A small program on it starts with Windows, takes new orders one at a time in arrival order, and prints them.
- Each order starts with a slip: order number, name, pages, amount and binding. (Proposed. It costs one sheet per order.)
- If the computer or printer is off, or paper runs out, orders wait and print afterwards. The customer's page shows "waiting".

## Two-sided printing
This printer cannot turn pages over by itself. It prints the first sides, a window on the shop computer says "Turn the stack over and click Continue", then it prints the second sides. Later orders wait until then.

## Approaches
| Way | Trade-off |
|---|---|
| **Online website and a print program on the shop PC (chosen)** | Customers use mobile data. Needs hosting and internet at the shop. |
| Website running on the shop PC, over shop Wi-Fi | No hosting, but every customer must join the Wi-Fi. |

## Rules (my proposals)
- Limits: 20 MB per file and 50 printed pages per order, to limit waste from misuse.
- Files are deleted from the server once printed, and after 24 hours at the latest.
- Price: ₹2 per printed side until you give your rates. Binding: staple ₹5, spiral ₹30.

## Left to the builder
Hosting service (start with a free plan if it fits), programming language, how Word files are converted to PDF, and the page's exact styling.
