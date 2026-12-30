# Fill the stats sheet by itself (about 10 minutes, once)

The script reads your stats every morning into the Google Sheet it's pasted into. It can only read. It can't post or delete.

## YouTube

You need two accounts for a minute: the one that owns this sheet, and the channel's Google account that owns the YouTube channel.

1. **Share the sheet.** Make an empty Google Sheet, press Share and add the channel's Google account as an **Editor**.
2. **Open a private window** (Chrome: File, New Incognito Window) and sign in **only** with the channel's Google account. Google doesn't support Apps Script in a window with several accounts signed in: pages come up as unavailable and buttons do nothing.
3. **Open the sheet** in that window, then **Extensions**, **Apps Script**.
4. **Paste the script.** Delete what's in `Code.gs` and paste everything from this folder's `Code.gs`.
5. **Paste the settings.** Press the gear (Project Settings), tick **Show "appsscript.json" manifest file in editor**, go back to the editor (`< >`), open `appsscript.json`, and replace all of it with this folder's `appsscript.json`. That switches on both YouTube services, so you don't need the Services button.
6. **Save, then run.** Press the save icon, pick **setup** in the bar at the top, and press **Run**. Google asks you to allow it: choose the channel's Google account. It asks to view your YouTube account and its reports, use this one spreadsheet, connect to an outside service (Instagram) and run on its own each morning. It can't post, edit or delete videos. Google may warn that it hasn't checked the app, because the app is your own script: Advanced, then Go to it.
7. **Check.** The Log tab should say how many YouTube posts were updated. "Instagram: not connected yet" is normal until the next part. From then on it refreshes itself every morning.

If the Log says the account has no YouTube channel, the wrong account ran it: go back to step 2.

## Instagram

Meta changed this in late 2026: new apps can only use "Unified login". Its screens get renamed often, so go by the meaning if a label differs. The account must be a professional one (Business or Creator) and public.

**The short way, if this feels like too much:** export a CSV from Meta Business Suite (Insights, Content, Export data) whenever you do the TikTok file. Nothing below is needed then.

0. **Let a Facebook account into your brand's portfolio.** Meta's developer site wants a Facebook sign-in, and Business Suite signed in with Instagram counts as someone else. In Business Suite: gear (Settings), **People**, **Invite people**, the email on your own Facebook account, **Full access**, and include the Instagram account. Accept from the email.
0. **Sign in and register.** Sign in with that Facebook account at developers.facebook.com (**Login**, top right), then press **Get Started** to register as a developer. That means accepting Meta's terms and confirming a phone number and email. Until you've done both, the apps page only says "the link you followed may be broken".
   **If the text code never comes:** many people report this. Stop pressing resend and wait a day, since repeat tries can get blocked. Until then, use the CSV above.
1. **Make an app.** On developers.facebook.com/apps, press **Create app** and give it any name. Choose the use case **Manage messaging & content on Instagram**, then your business portfolio (or make one, it's free). Finish, and don't publish it.
2. **Open the login page.** **Use cases**, **Customize**, then **API setup with Unified login**. Under **Permissions and features**, add `instagram_manage_insights`.
3. **Make a configuration.** Press **Create new configuration**. Token type: system user. Expiration: **Never**. Asset: Instagram accounts. Permissions: keep only `instagram_basic` and `instagram_manage_insights`. The template also ticks publishing, messaging and ads, so untick those. Then the token can read and nothing else.
4. **Add the account.** Under **Generate access tokens**, press **Add account**, pick **Instagram Tester**, and search the brand's username. Then, on instagram.com in a browser signed in as the brand: **Settings**, **Website permissions**, **Apps and websites**, **Tester invites**, accept.
5. **Make the token.** Refresh Meta's page and press **Generate token** beside the account. Share only your brand's portfolio and Instagram account. Copy the token: Meta shows it once.
6. **Put it in the script.** In the sheet's Apps Script (channel's Google account, private window): gear, **Script properties**, **Add script property**. Property: `INSTAGRAM_TOKEN`. Value: the token. If the token can see several accounts, add `INSTAGRAM_USERNAME` too. Save. Don't paste it in a chat, a doc or a cell.
7. **Run setup again.** The Log tab should say how many Instagram posts were updated.

| If the Log says | Do this |
|---|---|
| permission, or (#10) | The configuration lacks `instagram_manage_insights`. Fix step 3, then make a new token. |
| no Instagram account on this token | Make the token again and tick the brand's account in step 5. |

A token from an older app starts with `IG`. The script knows both kinds, and renews the older kind by itself.

## TikTok

TikTok has no simple way to do this. On a computer: profile picture, **View Analytics**, the **Content** tab (not Overview), last 28 days, download. Do it every two to four weeks, and put the file in `data/real/` with the last day it covers in its name, like `tiktok_content_2026-12-29.csv`.
