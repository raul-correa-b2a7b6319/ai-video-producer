/**
 * Video stats sheet. Every morning this fills the "Posts" tab with every YouTube and Instagram post and its numbers.
 * It only reads stats. It can't post, edit or delete anything on your accounts.
 *
 * YouTube needs no key: it uses the Google account you allow when you run setup().
 * Instagram needs a token, saved in Project Settings > Script properties as INSTAGRAM_TOKEN. Never paste it in a cell or a chat.
 */
const COLS = ['platform', 'post_id', 'title', 'posted_at', 'duration_s', 'views', 'likes', 'comments', 'shares', 'saves', 'reach',
  'avg_watch_s', 'avg_watch_pct', 'follows', 'updated'];
const LOG = ['when', 'platform', 'result'];

/** Run this once. It fills the sheet and sets the daily refresh. */
function setup() {
  ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === 'refresh').forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('refresh').timeBased().everyDays(1).atHour(6).create();
  refresh();
}

function refresh() {
  [['youtube', youtubePosts], ['instagram', instagramPosts]].forEach(([name, read]) => {
    try {
      const rows = read();
      if (rows === null) { log(name, 'not connected yet'); return; }
      save(rows);
      log(name, rows.length + ' posts updated');
    } catch (e) {
      log(name, 'FAILED: ' + String(e.message || e).replace(/access_token=[^&\s]+/g, 'access_token=hidden'));
    }
  });
}

function youtubePosts() {
  const ch = YouTube.Channels.list('contentDetails', { mine: true }).items;
  if (!ch || !ch.length) throw new Error('This Google account has no YouTube channel. Allow the account that owns your channel.');
  const uploads = ch[0].contentDetails.relatedPlaylists.uploads;
  const ids = [];
  let page;
  do {
    const r = YouTube.PlaylistItems.list('contentDetails', { playlistId: uploads, maxResults: 50, pageToken: page });
    r.items.forEach(i => ids.push(i.contentDetails.videoId));
    page = r.nextPageToken;
  } while (page);
  const rows = {};
  for (let i = 0; i < ids.length; i += 50) {
    const part = ids.slice(i, i + 50);
    YouTube.Videos.list('snippet,contentDetails,statistics', { id: part.join(',') }).items.forEach(v => {
      const s = v.statistics;
      rows[v.id] = { platform: 'youtube', post_id: v.id, title: v.snippet.title, posted_at: v.snippet.publishedAt,
        duration_s: seconds(v.contentDetails.duration), views: s.viewCount, likes: s.likeCount, comments: s.commentCount };
    });
    const a = YouTubeAnalytics.Reports.query({ ids: 'channel==MINE', startDate: '2020-01-01', endDate: day(new Date()), dimensions: 'video',
      metrics: 'views,averageViewDuration,averageViewPercentage,shares,subscribersGained', filters: 'video==' + part.join(','),
      maxResults: 50, sort: '-views' });
    (a.rows || []).forEach(([id, , dur, pct, sh, subs]) => {
      if (rows[id]) Object.assign(rows[id], { avg_watch_s: dur, avg_watch_pct: pct, shares: sh, follows: subs });
    });
  }
  return Object.values(rows);
}

function instagramPosts() {
  const props = PropertiesService.getScriptProperties();
  let token = (props.getProperty('INSTAGRAM_TOKEN') || '').trim();
  if (!token) return null;
  const get = u => {
    const r = UrlFetchApp.fetch(u, { muteHttpExceptions: true });
    const j = JSON.parse(r.getContentText());
    if (r.getResponseCode() !== 200) throw new Error('Instagram: ' + (j.error ? j.error.message : r.getResponseCode()));
    return j;
  };
  // Meta has two kinds of token. Apps made since late 2026 use Unified login: it lives on graph.facebook.com and needs no renewing.
  // Older apps give a token that starts with IG: it lives on graph.instagram.com and has to be renewed within 60 days.
  const older = token.startsWith('IG');
  const base = older ? 'https://graph.instagram.com/' : 'https://graph.facebook.com/v26.0/';
  if (older && Date.now() - Number(props.getProperty('INSTAGRAM_RENEWED') || 0) > 7 * 864e5) {
    try {
      token = get(base + 'refresh_access_token?grant_type=ig_refresh_token&access_token=' + token).access_token;
      props.setProperties({ INSTAGRAM_TOKEN: token, INSTAGRAM_RENEWED: String(Date.now()) });
    } catch (e) { log('instagram', 'token not renewed yet; a new token has to be a day old first'); }
  }
  let who = 'me';
  if (!older) {
    const mine = get(base + 'me/assigned_instagram_accounts?fields=id,username&access_token=' + token).data || [];
    const want = (props.getProperty('INSTAGRAM_USERNAME') || '').toLowerCase();
    const pick = mine.find(x => want && (x.username || '').toLowerCase() === want) || (mine.length === 1 ? mine[0] : null);
    if (!pick) throw new Error(mine.length ? 'several accounts on this token: ' + mine.map(x => x.username).join(', ')
      : 'no Instagram account on this token. Make it again and tick your brand\'s account when Meta asks which to share.');
    who = pick.id;
  }
  const rows = [];
  let refused = '';
  let url = base + who + '/media?fields=id,caption,media_product_type,timestamp,like_count,comments_count&limit=50&access_token=' + token;
  while (url) {
    const d = get(url);
    d.data.filter(m => m.media_product_type === 'REELS').forEach(m => {
      const v = {};
      try {
        get(base + m.id + '/insights?metric=views,reach,saved,shares,ig_reels_avg_watch_time&access_token=' + token).data
          .forEach(x => { v[x.name] = x.values && x.values.length ? x.values[0].value : ''; });
      } catch (e) { refused = String(e.message || e); return; }          // one old reel without stats shouldn't stop the rest
      rows.push({ platform: 'instagram', post_id: m.id, title: (m.caption || '').split('\n')[0], posted_at: m.timestamp, views: v.views, reach: v.reach,
        saves: v.saved, shares: v.shares, likes: m.like_count, comments: m.comments_count,
        avg_watch_s: v.ig_reels_avg_watch_time ? v.ig_reels_avg_watch_time / 1000 : '' });
    });
    url = d.paging && d.paging.next;
  }
  if (!rows.length && refused) throw new Error(refused);
  return rows;
}

/** Update a post's row if it's there, add it if it isn't. Rows you typed yourself stay. */
function save(rows) {
  const sh = tab('Posts', COLS);
  const old = sh.getDataRange().getValues().slice(1);
  const at = {};
  old.forEach((r, i) => { at[r[0] + '|' + r[1]] = i; });
  rows.forEach(r => {
    const line = COLS.map(c => c === 'updated' ? day(new Date()) : (r[c] === undefined || r[c] === null ? '' : r[c]));
    line[2] = String(line[2]).replace(/^[=+\-@]/, "'$&");          // a title must never run as a formula
    const k = r.platform + '|' + r.post_id;
    if (k in at) old[at[k]] = line; else { at[k] = old.length; old.push(line); }
  });
  if (old.length) sh.getRange(2, 2, old.length, 1).setNumberFormat('@');      // long ids stay text, or Sheets rounds them
  if (old.length) sh.getRange(2, 1, old.length, COLS.length).setValues(old);
}

function log(name, msg) {
  const sh = tab('Log', LOG);
  sh.appendRow([new Date(), name, msg]);
  if (sh.getLastRow() > 200) sh.deleteRows(2, 100);
}

function tab(name, head) {
  const ss = SpreadsheetApp.getActive();
  let sh = ss.getSheetByName(name);
  if (!sh) sh = ss.insertSheet(name);
  if (!sh.getLastRow()) { sh.getRange(1, 1, 1, head.length).setValues([head]); sh.setFrozenRows(1); }
  return sh;
}

function seconds(iso) {
  const m = /^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$/.exec(iso || '');
  return m ? (+m[1] || 0) * 3600 + (+m[2] || 0) * 60 + (+m[3] || 0) : '';
}

function day(d) { return d.toISOString().slice(0, 10); }
