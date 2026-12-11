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

## Browser sync (optional)
Switch on **Browser sync** in the popup and the app can ask this browser, every few minutes, to open your X List (or an IPO search) in a background tab, read it once and close it. It uses the X login you already have in this Chrome, so no second window and no second login. The app decides when a read is allowed: at most one per 30 minutes in market hours, and a long pause after any login wall, rate limit or challenge. Chrome has to be open. In this mode (and only this mode) the extension scrolls a few screens in the tab it opened itself, at an ordinary pace; it never clicks, types, likes, follows or posts.
