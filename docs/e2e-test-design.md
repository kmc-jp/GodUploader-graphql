# E2Eテスト 設計ドキュメント

## 1. 目的

GodUploader のフロントエンド (React + Relay) とAPIサーバー (FastAPI + GraphQL) を実際に起動し、
ブラウザ (Playwright + Chromium) から操作して、画面遷移・データ永続化・外部サービス連携を
一気通貫で確認する E2E テストを導入する。

既存のテストとの関係は以下の通り。

| 種別 | 対象 | 外部サービス | DB |
| --- | --- | --- | --- |
| `api/tests` (pytest) | GraphQLスキーマ・モデル | mocket でソケットレベルにモック | in-memory SQLite |
| `front/src/**/*.test.tsx` (vitest) | Reactコンポーネント | なし (Relayをモック) | なし |
| **E2E (本ドキュメント)** | ブラウザ〜フロント〜API〜DB | **Go製モックサーバー** | **テスト用SQLiteファイル** |

## 2. スコープ

### 対象とするシナリオ (初期実装)

1. 作品のアップロード (画像・タイトル・キャプション・タグ) → 作品詳細ページに遷移し内容が表示される
2. Slack通知あり (サムネイル付き) でアップロード → Gyazoに画像がアップロードされ、
   Slackの `chat.postMessage` が選択したチャンネルに対して呼ばれる
3. Slack通知あり (サムネイル無し) でアップロード → Gyazoは呼ばれず、Slackのみ呼ばれる
4. 投稿先チャンネルの選択肢がSlackモック (`conversations.list`) の内容から構成される
5. SlackやGyazoへのリクエストが失敗してもアップロード自体は成功し、警告が表示される (モックサーバーの障害注入を利用)
6. Twitterにも投稿する設定でアップロード → `media/upload` と `statuses/update` が呼ばれる
7. 作品へのコメント・いいね
    - 長すぎるコメントはエラーが表示され、入力した内容を書き直して投稿できる
8. 作品情報の編集 (画像の差し替えを含む)・削除
9. 一覧系ページ (トップ / タグ一覧 / タグ別作品一覧 / ユーザーページ) に投稿した作品が表示される
10. ページ遷移 (`tests/navigation.spec.ts`)
    - ヘッダーのリンク (アップロード / マイページ / タグ検索 / トップ) と、マイページのユーザーページへのリダイレクト
    - 作品詳細ページから同じユーザーの前後の作品への遷移 (他のユーザーの作品は含まれない)
    - 作品詳細ページのタグ・投稿者リンクからの遷移と、ブラウザの戻る・進む
    - 記号 (`%`・`/`・`?` など) を含むタグのリンクからの遷移
    - トップページの「もっと見る」から最新の絵の一覧への遷移と、年齢制限による絞り込み (URLの `mode` と連動)
    - 年齢制限のある作品の詳細ページから、同じ年齢制限の一覧への遷移
    - `R-18`・`R-18G` のタグページから、同じ年齢制限の一覧へのリダイレクト
    - アップロード完了時の遷移が履歴を置き換える (戻るとアップロード画面ではなく元のページに戻る)
    - 旧URL (`/illust/:folder_id`) から作品詳細ページへのリダイレクト
    - 存在しないページ・作品での表示
11. 一覧の無限スクロール (`tests/infinite-scroll.spec.ts`)
    - ユーザーページ: 最初は新しい順に40件、スクロールするたびに20件ずつ古い作品が追加され、
      最後まで読み込むとそれ以上リクエストしない
    - タグ別の作品一覧: スクロールで、そのタグが付いた続きの作品だけが読み込まれる
    - 最新の絵の一覧: スクロールで続きが読み込まれる。年齢制限で絞り込んだ場合は続きもその年齢制限の作品だけになる
12. 複数の画像をドラッグ&ドロップで並び替えてアップロード → 並び替えた順番でプレビュー・保存される
13. 手書き投稿 (`tests/tegaki.spec.ts`)
    - お絵描き画面 (`/tegaki`) のキャンバスにマウスで描いた絵を投稿 → `tegaki_du` タグ付きの作品として、描いた通りの画像が保存される
    - 「全て消す」(背景色での塗りつぶし)・「元に戻す」・「やり直す」の結果が、投稿した画像に反映される
14. 複数の画像をキーボードで並び替え → 並び替えた順番でプレビューされる
15. アップロード画面で追加した画像の削除 → 選んだ画像だけがプレビューから消える
16. ユーザー情報の編集 (`tests/account.spec.ts`)
    - 表示名を変更すると、リロード後も変更が反映されている
    - 長すぎる表示名はエラーが表示され、変更されない
17. アニメーションGIFのアップロード (`tests/animated-gif.spec.ts`)
    - 作品詳細ページのWebPと一覧のサムネイルで、大きさ・フレーム数・各フレームの色と表示時間が正しい

### 対象外

- お絵描き機能 (`/tegaki`) のキャンバス操作の網羅的な確認 (タッチ操作・キーボードショートカット・DLなど。将来の拡張とする)
- 本番の nginx が担う認証 (`X-Forwarded-User` の付与) やファイルサイズ制限 (413) の再現
- 複数ブラウザでの確認 (初期は Chromium のみ)

## 3. 全体構成

```
┌────────────────────┐
│ Playwright (Chromium)│  X-Forwarded-User ヘッダを付与してアクセス (nginxの代わり)
└─────────┬──────────┘
          │ http://localhost:15173
┌─────────▼──────────┐
│ Vite dev server     │  /api, /public を API にプロキシ
│ (front)             │
└─────────┬──────────┘
          │ http://localhost:15000
┌─────────▼──────────┐        ┌─────────────────────────────┐
│ FastAPI (api)       │──────▶│ Go製モックサーバー (e2e/mockserver)   │
│  DB: e2e/.tmp/api/   │ HTTP  │  :18080 Slack / Gyazo / 管理API      │
│  public: e2e/.tmp/   │ HTTPS │  :18443 Twitter (自己署名証明書)      │
└────────────────────┘        └──────────────▲──────────────┘
                                              │ 管理API (/__admin/...)
                                  Playwright のテストコードから
                                  記録されたリクエストの検証・障害注入
```

3つのプロセス (モックサーバー → API → フロント) は Playwright の `webServer` 設定で
この順に起動し、ヘルスチェックURLが応答するまで待ってからテストを開始する。

### ディレクトリ構成

```
e2e/
├── package.json            # @playwright/test のみに依存する独立したnpmプロジェクト
├── playwright.config.ts    # webServer (3プロセス) とブラウザ設定
├── tsconfig.json
├── scripts/
│   └── start-api.sh        # テスト用DB・公開ディレクトリを作り直してAPIを起動する
├── fixtures/               # アップロードに使う画像
├── helpers/
│   ├── mockServer.ts       # モックサーバー管理APIのクライアント
│   ├── fixtures.ts         # Playwright の test.extend (ユーザー・モックのリセット等)
│   └── seed.ts             # GraphQL API を直接呼んでテストデータを投入する
├── tests/
│   └── *.spec.ts
└── mockserver/             # Go製モックサーバー (独立したGoモジュール)
    ├── go.mod
    ├── main.go             # 起動オプション・HTTP/HTTPSサーバーの起動
    ├── server.go           # ルーティング・管理API・記録と障害注入の共通処理
    ├── recorder.go         # リクエストの記録
    ├── stub.go             # 障害注入 (レスポンスの差し替え)
    ├── slack.go
    ├── gyazo.go
    ├── twitter.go
    ├── tls.go              # テスト用認証局とサーバー証明書の生成
    └── server_test.go
```

## 4. 外部サービスの差し替え方針

APIサーバーが利用しているSDKはいずれも接続先を変更できるので、**接続先URLを環境変数で設定可能にする**
ことでモックサーバーに向ける。デフォルト値は本番の接続先のままにし、既存の挙動は変えない。

| サービス | SDK | 追加する設定 (環境変数) | デフォルト |
| --- | --- | --- | --- |
| Slack | `slack_sdk.WebClient(base_url=...)` | `SLACK_API_BASE_URL` | `https://www.slack.com/api/` |
| Gyazo | `gyazo.Api(api_url=..., upload_url=...)` | `GYAZO_API_URL`, `GYAZO_UPLOAD_URL` | `https://api.gyazo.com`, `https://upload.gyazo.com` |
| Twitter | `tweepy.API(host=..., upload_host=...)` | `TWITTER_API_HOST`, `TWITTER_UPLOAD_HOST` | `api.twitter.com`, `upload.twitter.com` |

### Twitter (tweepy) の HTTPS について

tweepy はスキームが `https://` 固定でホスト名しか変更できない。そのためモックサーバーは
HTTP とは別に **HTTPS のポートも待ち受け**、起動時に自己署名証明書 (`localhost` / `127.0.0.1` 向け) を生成して
PEMファイルに書き出す。APIサーバーは `REQUESTS_CA_BUNDLE` にそのPEMを指定して起動する
(tweepy・python-gyazo は requests を使うため、この環境変数で信頼するCAを差し替えられる)。

### Gyazo クライアントの生成タイミング

現状 `gyazo.Api` はモジュール読み込み時に生成されているが、Slack と同様に呼び出し時に生成するよう変更する
(設定値の変更がテストや起動方法に依存しないようにするため)。

## 5. Go製モックサーバー

### 5.1 方針

- 標準ライブラリ (`net/http`, `crypto/tls`, `crypto/x509`) のみで実装し、外部依存を持たない
- 受け取ったリクエストはすべてメモリ上に記録し、管理APIから取得できるようにする
- 正常系のレスポンスは実サービスのドキュメントに沿った最小限のJSONを返す
- 管理APIで「次のN回は指定したステータス・ボディを返す」という障害注入ができる

### 5.2 起動オプション

| フラグ | 既定値 | 説明 |
| --- | --- | --- |
| `-addr` | `127.0.0.1:18080` | HTTP の待ち受けアドレス (Slack / Gyazo / 管理API) |
| `-tls-addr` | `127.0.0.1:18443` | HTTPS の待ち受けアドレス (Twitter)。空文字なら無効 |
| `-tls-cert-out` | (空) | 生成した自己署名証明書 (PEM) の書き出し先 |
| `-public-url` | `http://127.0.0.1:18080` | Gyazo の画像URLなど、レスポンスに含める自身のURL |

### 5.3 外部サービスのエンドポイント

| サービス | メソッド・パス | 振る舞い |
| --- | --- | --- |
| Slack | `GET/POST /slack/api/conversations.list` | 固定のパブリックチャンネル一覧 (`graphics`=`C039TN7Q1`, `general`, `random`) を返す。`cursor` によるページングにも対応 |
| Slack | `POST /slack/api/chat.postMessage` | `channel` が存在すれば `ok: true`、存在しなければ `ok: false, error: channel_not_found` |
| Slack | 上記以外の `/slack/api/*` | `ok: false, error: unknown_method` |
| Gyazo | `POST /gyazo/upload/api/upload` | multipart の `imagedata` を保存し、`url` が `/gyazo/images/{id}.{ext}` を指すJSONを返す |
| Gyazo | `GET /gyazo/images/{id}.{ext}` | 保存した画像を返す (Slackメッセージ内の画像URLが実在するようにする) |
| Twitter | `POST /1.1/media/upload.json` (HTTPS) | `media_id` を採番して返す |
| Twitter | `POST /1.1/statuses/update.json` (HTTPS) | 投稿されたツイートを返す |

認証情報の受け渡しも確認できるよう、以下の場合はエラーを返す。

- Slack: `Authorization: Bearer <token>` が無ければ `ok: false, error: not_authed`
- Gyazo: `access_token` パラメーターも `Authorization: Bearer <token>` ヘッダも無ければ 401
  (python-gyazo はヘッダで送るため、両方を受け付ける)
- Twitter: `Authorization: OAuth ...` ヘッダが無ければ 401

TLS用の証明書は「テスト用認証局」と「それで署名したサーバー証明書」の2枚を起動時に生成し、
認証局の証明書を `-tls-cert-out` に書き出す。Python 3.13 以降は証明書の検証が厳格
(`VERIFY_X509_STRICT`) なので、自己署名のサーバー証明書1枚で済ませずに分けている。

### 5.4 管理API

| メソッド・パス | 説明 |
| --- | --- |
| `GET /healthz` | 起動確認用 |
| `GET /__admin/requests?service=slack&endpoint=chat.postMessage` | 記録したリクエストの一覧。`service`・`endpoint` は省略可 |
| `DELETE /__admin/requests` | 記録したリクエストを消去 |
| `POST /__admin/stubs` | 障害注入の登録。`{"service":"slack","endpoint":"chat.postMessage","status":200,"body":{...},"times":1}` |
| `DELETE /__admin/stubs` | 障害注入をすべて解除 |
| `POST /__admin/reset` | リクエスト記録・障害注入・アップロード済み画像をすべて初期化 |

記録するリクエストの形式:

```json
{
  "service": "slack",
  "endpoint": "chat.postMessage",
  "method": "POST",
  "path": "/slack/api/chat.postMessage",
  "headers": {"Authorization": ["Bearer xoxb-e2e"]},
  "params": {"channel": "C039TN7Q1", "text": "..."},
  "receivedAt": "2026-12-14T12:34:56.789Z"
}
```

`params` には クエリ文字列・`application/x-www-form-urlencoded`・`multipart/form-data` (ファイル以外)・
`application/json` のいずれで送られてきても、トップレベルのキーと値を格納する。
JSONの値は文字列化せずそのまま保持する (Slack の `attachments` などを検証できるようにする)。
multipart のファイルは `files` に `{"field": ..., "filename": ..., "size": ...}` として記録する。

## 6. テスト用データベース

- `e2e/scripts/start-api.sh` が起動のたびに `e2e/.tmp/api/` を作り直す
  - `e2e/.tmp/api/god.db` に `api/schema.sql` を流し込み、`prepare_unknown_user.py` と
    `freeze_edit_for_tegaki_du.py` を実行する (本番の `init_db.sh` と同じ初期状態)
  - `e2e/.tmp/api/public/{illusts,thumbnail,webp}` をアップロード先 (`PUBLIC_FOLDER`) にする
  - モックサーバーが書き出す認証局の証明書 (`e2e/.tmp/mockserver-ca.pem`) は消さない
- Playwright の `webServer` は `reuseExistingServer: false` とし、`npm test` のたびに必ず空のDBから始める
- `sqlite3` コマンドに依存しないよう、スキーマの流し込みは Python の `sqlite3` モジュールで行う
- `e2e/.tmp/` は `.gitignore` に追加する

### テスト間のデータ分離

DBはテストの実行全体で1つを共有し、テストごとの初期化は行わない。代わりに以下の規約で分離する。

- 各テストは **ユニークな KMCID のユーザー** としてアクセスする (`X-Forwarded-User` に `e2e-<ランダム>` を設定)。
  APIは未知のKMCIDのアカウントを自動作成するので、事前のデータ投入は不要
- 作品タイトル・タグ名にもランダムな接尾辞を付け、他のテストのデータと衝突しないようにする
- モックサーバーの記録は共有されるため、検証時はタイトル等で自分のリクエストを絞り込む
- SQLite への同時書き込みによるロックを避けるため、`workers: 1` で直列実行する

この方針により、テスト専用のリセットAPIを本番コードに追加せずに済む。

## 7. APIサーバーの起動設定

`start-api.sh` は以下の環境変数を設定して `uvicorn` で起動する。
`api/.env` に開発者の実トークンが書かれていても、`load_dotenv` は既存の環境変数を上書きしないため、
ここで明示的に設定した値が優先される (外部サービス関連の変数はすべて明示的に設定する)。

| 環境変数 | 値 |
| --- | --- |
| `DB_URL` | `sqlite:///<repo>/e2e/.tmp/api/god.db` |
| `PUBLIC_FOLDER` | `<repo>/e2e/.tmp/api/public` |
| `BASE_URL` | `http://localhost:15173/` (同一オリジンチェック・各種URLの基準) |
| `SLACK_TOKEN` | `xoxb-e2e-dummy` |
| `SLACK_API_BASE_URL` | `http://127.0.0.1:18080/slack/api/` |
| `GYAZO_ACCESS_TOKEN` | `gyazo-e2e-dummy` |
| `GYAZO_API_URL` / `GYAZO_UPLOAD_URL` | `http://127.0.0.1:18080/gyazo/api` / `http://127.0.0.1:18080/gyazo/upload` |
| `TWITTER_*` (認証情報4つ) | ダミー値 |
| `TWITTER_API_HOST` / `TWITTER_UPLOAD_HOST` | `127.0.0.1:18443` |
| `REQUESTS_CA_BUNDLE` | `<repo>/e2e/.tmp/mockserver-ca.pem` |

また、APIサーバーがモックサーバー以外に通信しないよう `HTTP_PROXY` などのプロキシ設定は外して起動する
(プロキシ経由になるとローカルのモックサーバーに到達できない環境もあるため)。

## 8. フロントエンドの起動設定

- Vite の開発サーバーを `--port 15173 --strictPort` で起動する
- `VITE_BASENAME=http://localhost:15173` を環境変数で渡す (`.env.development` より優先される)
- `vite.config.mts` のプロキシ先を環境変数 `API_PROXY_TARGET` で上書き可能にする (既定は従来通り `http://localhost:5000`)
- アップロードした画像 (`/public/...`) もAPIから配信されるので、`/public` もプロキシ対象に追加する

### 認証

本番では nginx が `X-Forwarded-User` を付与している。E2Eでは Playwright の `extraHTTPHeaders` で
このヘッダを付与し、Viteのプロキシ経由でAPIまで届ける。

### 同一オリジンチェック

GraphQL API への POST は、`Sec-Fetch-Site` が `same-origin` であることを要求する。このヘッダがない場合は、
`Origin` が `BASE_URL` のオリジンと一致することを要求する。ブラウザはこれらのヘッダを自動で付与し、
Viteのプロキシもそのまま転送するため、`BASE_URL` をフロントのオリジンに合わせておけば画面操作では追加の対応は不要。
`helpers/seed.ts` のようにAPIを直接呼び出す場合は、`Origin` を明示的に付与する。

## 9. テストの記述方針

- ロケーターはラベル・ロール・表示テキストを優先する (`getByLabel`, `getByRole`)
- 外部サービス連携の検証は、画面上の結果に加えて `helpers/mockServer.ts` 経由で
  モックサーバーの記録を取得して行う
- 共通処理は `helpers/fixtures.ts` の `test.extend` にまとめる
  - `kmcid`: テストごとのユニークなユーザー (`extraHTTPHeaders` に反映)
  - `mockServer`: 管理APIのクライアント。テスト終了時に障害注入を解除する
  - `uploadArtwork()`: アップロード画面を操作して作品を投稿するヘルパー。
    アップロードに失敗してエラーが表示された場合は、タイムアウトを待たずにその内容で失敗させる
- 大量のデータが必要なテスト (無限スクロールなど) は、画面操作ではなく `helpers/seed.ts` で
  GraphQL API (`uploadArtwork`) を直接呼んで作品を投入する。画像は 16x16 の小さなPNG (`fixtures/small.png`) を使い、
  サムネイル生成の負荷を抑える。作成日時の順序を保つため直列に投入する
- 画面構造に起因する注意点
  - タグ入力欄は `datalist` 付きの `input` なので `combobox` ロールになる。Slackのチャンネル選択は `select` 要素で探す
  - コメント一覧は `ListGroup.Item` (div要素) なので `listitem` ロールを持たない。`.list-group-item` で探す
  - 作品カードごとに画像読み込み中のスピナー (`role="status"`) があるので、無限スクロールの読み込み中表示は
    `InfiniteScroll` コンポーネントが付ける `data-testid="infinite-scroll-loader"` で探す

## 10. 実行方法

```bash
# 事前準備 (初回のみ)
cd api && poetry install
cd front && npm ci
cd e2e && npm ci && npx playwright install chromium

# 実行
cd e2e && npm test
```

モックサーバー単体のテストは `cd e2e/mockserver && go test ./...` で実行する。

## 11. CI

`.github/workflows/e2e.yml` を追加し、`api/**`・`front/**`・`e2e/**` の変更時に実行する。

1. Go / Python (poetry) / Node.js をセットアップ
2. `go test ./...` (モックサーバー単体テスト)
3. `api` で `poetry install`、`front` と `e2e` で `npm ci`
4. `npx playwright install --with-deps chromium`
5. `npm test` (失敗時は `playwright-report/` をアーティファクトとして保存)

## 12. 実装ステップ

1. [x] APIサーバー: 外部サービスの接続先を設定可能にする (+ pytest)
2. [x] Go製モックサーバーの実装 (+ `go test`)
3. [x] フロント: Viteのプロキシ設定を環境変数で変更可能にする
4. [x] `e2e/` プロジェクトの作成 (Playwright設定・起動スクリプト・ヘルパー)
5. [x] テストシナリオの実装 (2章の 1〜15)
6. [x] CIワークフロー・READMEの追記

## 13. 今後の拡張候補

- お絵描き機能 (`/tegaki`) のタッチ操作・キーボードショートカット・DL
- タグの編集 (`updateTag`)
- Firefox / WebKit での実行
