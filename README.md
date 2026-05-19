# 地球接近天体ウォッチ (NASA JPL SSD Service)

NASA JPL Solar System Dynamics の API を利用した超シンプルな Web サービスです。
今後 Earth に接近する小惑星・彗星 (Close Approach Data) を一覧表示し、小天体名で
SBDB ルックアップもできます。Vercel にデプロイして使えます。

## 構成

- `index.html`, `app.js`, `styles.css` — フロントエンド (バニラ HTML/CSS/JS、プロジェクト直下)
- `api/cad.js` — Close Approach Data API のプロキシ (Vercel Serverless Function)
- `api/sbdb.js` — Small-Body Database Lookup API のプロキシ
- `vercel.json` — Vercel 設定

利用 API ドキュメント:
- CAD: https://ssd-api.jpl.nasa.gov/doc/cad.html
- SBDB: https://ssd-api.jpl.nasa.gov/doc/sbdb.html

## ローカル開発

```bash
npm install -g vercel
vercel dev
```

ブラウザで http://localhost:3000 を開きます。

## Vercel へのデプロイ

1. GitHub の本リポジトリを Vercel にインポート (https://vercel.com/new)
2. Framework Preset は **Other** を選択
3. Build/Output 設定はデフォルトのままで OK (静的ファイル + `api/`)
4. (任意) Environment Variables に `NASA_API_KEY` を設定

> **メモ:** JPL SSD API はそもそも API キーを必要としません。`NASA_API_KEY`
> を環境変数に設定するとリクエストに `api_key` パラメータが付与されます
> (api.nasa.gov 系エンドポイントを使いたくなった場合の備えとして残しています)。
> **キー文字列をリポジトリにコミットしないでください** — 必ず Vercel の
> Environment Variables 経由で渡してください。

## API エンドポイント

### `GET /api/cad`

JPL CAD API への薄いプロキシです。デフォルトで「今後 30 日、0.05 AU 以内、
最大 50 件、日付昇順」で問い合わせます。

クエリ例:
- `/api/cad?date-min=now&date-max=%2B7&pha=true` — 今後 7 日の PHA のみ
- `/api/cad?dist-max=0.01&limit=20` — 0.01 AU 以内、最大 20 件

### `GET /api/sbdb?sstr=<name>`

小天体検索 (例: `Apophis`, `Bennu`, `433`)。
