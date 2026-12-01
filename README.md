# CA Strategic Goals Dashboard (GitHub Pages)

Board-facing dashboard for California's Credit Unions' 2027–2029 Strategic Plan. Static site: no server, no database. Every page reads one data file, `data/dashboard.js`. Replace that file and the whole site updates.

## What's in the repository

| Path | What it is |
| --- | --- |
| `index.html` | Goals page: four goal tiles; click one for status, evidence, and inputs |
| `history.html` | Status by reporting period, and input values by period for a chosen goal |
| `assets/app.js` | Shared code: asks for the passphrase, decrypts the data file, hands it to the page |
| `assets/styles.css` | Shared styling |
| `assets/logo.png` | California's Credit Unions / Fuel Solutions logo |
| `data/dashboard.js` | The data file. Encrypted. Written by the script; never edit by hand |
| `scripts/build_data.py` | Turns the workbook into `data/dashboard.js` |
| `.gitignore` | Blocks workbooks and unencrypted data if you use Git or GitHub Desktop |
| `.nojekyll` | Tells GitHub Pages to serve the files as they are |

The workbook (`Strategic Goals Dashboard Data.xlsx`) stays in SharePoint. It never goes to GitHub.

## One-time setup on your computer

1. Install Python 3 (python.org or the Microsoft Store). Fuel IT may need to do this.
2. Open a terminal in this folder and run:

   ```
   py -m pip install openpyxl cryptography
   ```

## One-time setup on GitHub

1. Use a GitHub organization the League owns, not a personal account. [Organization name and owners to confirm with IT.]
2. Create a repository, for example `ca-strategic-dashboard`. On the free plan it must be **public** for Pages to work.
3. On the repository page, choose **Add file → Upload files** and drag in everything in this folder except any `.xlsx` file. Commit.
4. Go to **Settings → Pages**. Under **Build and deployment**, set Source to **Deploy from a branch**, Branch to **main**, folder **/ (root)**. Save.
5. After a minute or two the site is live at `https://<organization>.github.io/<repository>/`.

## Updating the dashboard

1. Update the workbook in SharePoint and download a copy.
2. Check it:

   ```
   py scripts\build_data.py "C:\path\to\Strategic Goals Dashboard Data.xlsx" --check
   ```

   The script lists anything to fix (wrong Status wording, a GoalID that isn't on the Goals tab, a blank required cell) and writes nothing until it's clean.
3. Build the data file:

   ```
   py scripts\build_data.py "C:\path\to\Strategic Goals Dashboard Data.xlsx"
   ```

   Enter the board passphrase twice when asked.
4. In GitHub, open the `data` folder, choose **Add file → Upload files**, drag in the new `dashboard.js`, and commit. The site updates within a few minutes.
5. Delete the downloaded workbook copy.

## Workbook rules the script checks

- Tabs: Goals, Inputs, History, Inputs History.
- Status must be exactly `Improving`, `Stable`, or `Requires Attention`.
- Every GoalID on Inputs, History, and Inputs History must exist on Goals.
- Required columns can't be blank.

## Changing the passphrase

Run the build step with the new passphrase and upload the new `dashboard.js`. The old passphrase stops working once the new file is live. Share the new one with board members through the board portal or another channel the League already uses for board materials, never in the repository.

## What the passphrase does and doesn't do

- The data file is encrypted. Without the passphrase, the file on GitHub is unreadable.
- The page code, layout, and logo are public, because the repository is public.
- Anyone who has the passphrase can view the dashboard and pass it on. There are no individual logins and no record of who viewed it.
- Strength depends on the passphrase. Use a long one (the script requires at least 12 characters).
