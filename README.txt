上傳本壓縮包解壓後的所有檔案及資料夾到原 GitHub 儲存庫根目錄。

新增文章：編輯 data/posts.js 的 POSTS 陣列，複製一筆資料，修改 id（同分類不可重複）、kind（只能填 devlog 或 stories）、title、date（YYYY-MM-DD，列表會依日期新到舊自動排序）、summary、body。
草稿控制：draft 填 true 時文章不會顯示在列表，也無法用網址直接開啟；正式發布時把 draft 改成 false。kind 不要填 draft。
文章目前僅繁中（之後可在該筆資料加 translations 物件提供其他語言，格式見 js/posts.js 的 localizedPost）。首頁自動列出每類最新三筆。

新增日記：編輯 data/diary.json，複製一筆資料，修改 id、date、image（assets/diary/ 下的檔案路徑）、title 與 body 的各語言文字。日記頁先顯示最新 3 篇，其餘按「載入更多」展開。

雜貨店圖片放在 shop/assets/，shop 頁面以相對路徑引用，不要再把圖片 base64 內嵌進 HTML。
影片請先壓縮到 720p、單支盡量小於 3 MB 再上傳。

本機可直接開 index.html，若資料夾連結無法開啟，請使用本機 HTTP 伺服器或 GitHub Pages。
