# SRS Stationary: scan, upload, print

- `server.py`: the website and order queue
- `agent.py`: the print program for the shop computer
- `static/index.html`: the customer's page

## Test on one computer (no paper used)
First time only:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

Window 1:

```powershell
.\.venv\Scripts\python server.py
```

Copy `config.example.json` to `config.json` and set `shop_key` to the text in `data\shop_key.txt`.

Window 2:

```powershell
.\.venv\Scripts\python agent.py --dry-run test-prints
```

Open http://localhost:8000 and send a file. The printouts appear as PDFs in `test-prints`.

## Shop computer (after the website is online)
1. Install Python, and Microsoft Word if customers send Word files.
2. Copy this folder, without `.venv`, `data`, `test-prints` and `config.json`.
3. Run the two "First time only" commands.
4. Create `config.json`: the website's `https://` address and the shop key. Leave `printer` empty to use the default printer.
5. In Windows, make the Canon LBP6030B the default printer and set its paper size to A4.
6. Double-click `start-print-program.bat`. To start it with Windows, press Win+R, type `shell:startup`, and put a shortcut to that file there.

## First test on the Canon
Send a 4-page file with **Two sides**. Find which way the stack must go back into the tray. If the backs land on the wrong sheets, change `reverse_backs` to `true` in `config.json`.

## Not done yet
- Putting the website online (needs a hosting account with HTTPS, in your name).
- The QR code poster (needs the website address).
- Testing on the real printer.

## Limits
Edit `MAX_FILE` and `MAX_SIDES` in `core.py`. The app shows no prices; you collect money yourself.
