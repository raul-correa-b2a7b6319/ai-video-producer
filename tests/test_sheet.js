// node tests/test_sheet.js     Runs Code.gs against made-up Google and Instagram replies.
const fs = require('fs'), path = require('path'), vm = require('vm'), assert = require('assert');
const sheets = {};
const mk = () => { const g = []; return {
  getLastRow: () => g.length, setFrozenRows() {}, appendRow: r => g.push(r), deleteRows: (a, n) => g.splice(a - 1, n),
  getDataRange: () => ({ getValues: () => g.map(r => r.slice()) }),
  getRange: (r, c, n) => ({ setNumberFormat() {}, setValues: v => { for (let i = 0; i < n; i++) g[r - 1 + i] = v[i].slice(); } }), g }; };
let igFail = false, views = '10';
const props = { INSTAGRAM_TOKEN: 'IGSECRET', INSTAGRAM_USERNAME: 'example' };
const ctx = { console, Date, JSON, Number, String, Object, Error,
  SpreadsheetApp: { getActive: () => ({ getSheetByName: n => sheets[n], insertSheet: n => (sheets[n] = mk()) }) },
  ScriptApp: { getProjectTriggers: () => [], newTrigger: () => ({ timeBased: () => ({ everyDays: () => ({ atHour: () => ({ create() {} }) }) }) }) },
  PropertiesService: { getScriptProperties: () => ({ getProperty: k => props[k], setProperties: o => Object.assign(props, o) }) },
  YouTube: { Channels: { list: () => ({ items: [{ contentDetails: { relatedPlaylists: { uploads: 'U' } } }] }) },
    PlaylistItems: { list: (p, o) => o.pageToken ? { items: [{ contentDetails: { videoId: 'b' } }] } : { items: [{ contentDetails: { videoId: 'a' } }], nextPageToken: 'x' } },
    Videos: { list: () => ({ items: ['a', 'b'].map(id => ({ id, snippet: { title: id === 'a' ? '=BAD()' : 'Two', publishedAt: '2026-12-01T00:00:00Z' }, contentDetails: { duration: 'PT15S' }, statistics: { viewCount: views } })) }) } },
  YouTubeAnalytics: { Reports: { query: () => ({ rows: [['a', 10, 9, 60.5, 1, 2]] }) } },
  UrlFetchApp: { fetch: u => { let j, code = 200;
    if (igFail) { code = 400; j = { error: { message: 'bad access_token=SECRET2 here' } }; }
    else if (u.includes('refresh_access_token')) j = { access_token: 'IGSECRET2' };
    else if (u.includes('assigned_instagram_accounts')) j = { data: [{ id: '9', username: 'other' }, { id: '88', username: 'example' }] };
    else if (u.includes('graph.facebook.com') && u.includes('/me/media')) throw new Error('me is the system user there');
    else if (u.includes('noinsights/insights')) { code = 400; j = { error: { message: 'too old' } }; }
    else if (u.includes('insights')) j = { data: [{ name: 'views', values: [{ value: 159 }] }, { name: 'ig_reels_avg_watch_time', values: [{ value: 7000 }] }] };
    else j = { data: [{ id: 'r1', caption: 'Hi\nthere', media_product_type: 'REELS', timestamp: 't', like_count: 1 }, { id: 'p1', media_product_type: 'FEED' }, { id: 'noinsights', media_product_type: 'REELS' }] };
    return { getResponseCode: () => code, getContentText: () => JSON.stringify(j) }; } } };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, '../stats-sheet/Code.gs'), 'utf8'), ctx);
ctx.setup();
let g = sheets.Posts.g;
assert.equal(g.length, 4); assert.equal(g[1][2], "'=BAD()"); assert.equal(g[1][12], 60.5); assert.equal(g[1][4], 15); assert.equal(g[3][11], 7);
assert.equal(props.INSTAGRAM_TOKEN, 'IGSECRET2');
views = '99'; ctx.refresh(); g = sheets.Posts.g;
assert.equal(g.length, 4); assert.equal(g[1][5], '99');                          // updated in place, not added twice
props.INSTAGRAM_TOKEN = 'EAAnew'; ctx.refresh(); g = sheets.Posts.g;                   // Unified login token
assert.equal(g.length, 4); assert.equal(g[3][5], 159); assert.equal(sheets.Log.g.at(-1)[2], '1 posts updated'); assert.equal(props.INSTAGRAM_TOKEN, 'EAAnew');
props.INSTAGRAM_TOKEN = 'IGSECRET2'; igFail = true; ctx.refresh();
const last = sheets.Log.g.at(-1)[2]; assert(last.startsWith('FAILED') && !last.includes('SECRET2'), last);
console.log('sheet script: all checks passed');
