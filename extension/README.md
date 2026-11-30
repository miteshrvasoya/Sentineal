# QuantLens swing capture (Chrome extension)

Reads the posts you scroll past on X and sends them to **your own** QuantLens app. Read-only: it never clicks, scrolls, posts, likes or follows, and nothing leaves your computer.

## Install (2 minutes, free)
1. Open `chrome://extensions`, switch on **Developer mode** (top right).
2. Click **Load unpacked** and choose this `extension/` folder.
3. Pin the extension, click it, switch **Capture** on. Optionally list only the accounts you care about.
4. Make sure QuantLens is running (`make dev`), open your private X **List** (or any profile or home timeline) and scroll as you normally would.

The badge shows how many new posts were captured. Posts appear under **Swing** in the app.

## Notes
* X changes its page markup occasionally. If capture stops working, update `extractor.js` (it is the only file that reads X's pages; `make swing-test` checks it against saved page copies).
* Posts you capture live count as **prospective** evidence. Posts captured long after they were written (for example by scrolling back through a profile) are labelled **retrospective** and cannot prove skill, because you may have kept only the winners.
* Use a secondary X account if you like; the extension reads whatever page you have open.
