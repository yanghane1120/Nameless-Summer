# 排程佇列（scheduled/queue.json）

官網是 GitHub Pages 靜態站，沒有原生預約發布。這個佇列讓大家週日
一次把下週內容放好，GitHub Actions 會在台北時間到期時自動把內容
搬進正式官網並 commit，Pages 隨後部署。

## 怎麼用（週日批量的人看這裡）

1. 先把媒體檔（圖／影片）照平常方式上傳到 repo 的 assets 路徑。
   佇列只負責「到時把文字／卡片放上頁面」，不搬媒體檔。
2. 編輯 `scheduled/queue.json`，在 `items` 陣列裡加上這一週的項目，
   commit 到 main。內容會先公開在 repo 裡（LDX 已同意，非機密），
   但官網頁面要等 publish_at 到期才會出現。
3. 到期後 Actions 自動發布，並把已發布項目從佇列移除。
   不用再動手，也不要自己提前把內容貼進正式頁面。

每個項目都要有：

- `id`：全域唯一，建議用「IP-日期-短名」，例如 `diary-20270104`。
  重跑去重靠它，不要重複使用舊 id。
- `publish_at`：台北時間，格式 `2027-01-04T18:00:00+08:00`，
  也可以省略 `+08:00`（預設台北時間）。
- `type`：`diary_entry` 或 `html_insert`。

發布時刻對照（Actions 每天在這些台北時間檢查一次佇列）：
日記每天 18:00、雜貨店週三／四／日 12:27、周靜儀週三 09:30、
格物師週三 20:30、HAMAGM 週六 09:00、小米鹿門週日 20:27。
publish_at 寫表定時間即可；若 Actions 延遲，下一班會自動補發。

## 範例一：官采澄日記（diary_entry）

`entry` 就是要插入 `data/diary.json` 的一筆，格式和現有日記相同：
`id`（UUID）、`date`、`image`（assets/ 開頭的路徑）、`title` 與
`body` 是語言對照表，至少要有 `zh-Hant`。插入時依日期新到舊排序，
同 id 已存在就不會重複插入。

```json
{
  "id": "diary-20270104",
  "publish_at": "2027-01-04T18:00:00+08:00",
  "type": "diary_entry",
  "entry": {
    "id": "00000000-0000-4000-8000-000000000001",
    "date": "2027-01-04",
    "image": "assets/diary/example-20270104.webp",
    "title": { "zh-Hant": "範例標題", "en": "Example title" },
    "body": { "zh-Hant": "範例內文。\n第二段。" }
  }
}
```

## 範例二：HTML 片段（html_insert）

給 shop 卡片、周靜儀手札、格物師漫畫這類靜態 HTML 頁用。
`target` 是檔案路徑，`marker` 是檔案裡只出現一次的字串，
`position` 是插在 marker 前（before）或後（after），
`html` 是要插入的片段。發布後片段會被
`<!-- scheduled:<id> -->` 註解包住，重跑不會重複插入。

```json
{
  "id": "zhou-20270106",
  "publish_at": "2027-01-06T09:30:00+08:00",
  "type": "html_insert",
  "target": "zhou-jingyi-diary/index.html",
  "marker": "</main>",
  "position": "before",
  "html": "<article class=\"diary-entry\"><h2>範例標題</h2><p>範例內文。</p></article>"
}
```

常用插入點（現有頁面結構）：

- `shop/index.html` 新卡片放最前面：marker 用
  `<ul class="grid" id="grid">`，position 用 `after`。
- `shop/articles.html` 新文章接在最後：marker 用 `</main>`，
  position 用 `before`（文章由舊到新排列）。
- `zhou-jingyi-diary/index.html` 新手札：marker 用 `</main>`，
  position 用 `before`。

marker 必須在檔案裡恰好出現一次，否則整批發布會失敗並停在佇列裡
等修正（不會寫壞任何檔案）。之後若要在頁面加專用註解 marker
（例如 `<!-- scheduled-insert:shop -->`），記得全檔只能有一個。

## 注意

- 一次到期多項會在同一個 commit 一起發布；其中一項格式錯誤，
  整批都不會寫入，先修好再等下一班或手動觸發 workflow。
- 手動觸發：GitHub repo 的 Actions 頁 → Publish scheduled content
  → Run workflow。可以先勾 dry_run 只驗證不發布。
- 不要把 token 或密碼寫進佇列或任何檔案；Actions 用內建權限推 main。
