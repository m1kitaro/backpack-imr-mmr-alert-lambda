# DeginDoc: Backpack Borrow/Lend ポジション監視 Lambda

## 目的

Backpack Exchange の Borrow/Lend ポジションを定期的に取得し、清算リスクが高い場合に Discord に通知する。

今回のマイルストーン（最初のゴール）は **`GET /api/v1/borrowLend/positions` をAWS Lambdaからコールできる状態** にする。

## 背景

- 監視対象: Borrow/Lend のポジション（借り/貸し）
- 実行環境: AWS Lambda（後続で EventBridge Schedule で定期実行を想定）
- 通知先: Discord Webhook（後続で実装）

## スコープ

### 今回（MVP）

- Backpack REST API の `GET /api/v1/borrowLend/positions` を **署名付きで** 呼び出す
- （清算リスク判定のため）`GET /api/v1/capital/collateral` を **署名付きで** 呼び出し、`MarginAccountSummary` を取得する
- レスポンス（JSON配列）を受け取り、最低限ログ出力できる
- 閾値に達した場合は Discord Webhook に通知する
- ローカルで `pytest` によりテスト実行できる

### 後続（今回の次のステップ）

- 清算リスク判定ロジック（例: margin / liquidationPrice / health など）を定義して実装
- Discord Webhook 通知（エスカレーション・抑制・重複防止）
- 監視運用（メトリクス、アラート、リトライ、レート制限対応）

## 参照（根拠）

- `openapi.json` の `info.description` に認証方式（ED25519署名）と署名文字列生成手順が記載されている
- `openapi.json` の `/api/v1/borrowLend/positions` に **Instruction: `borrowLendPositionQuery`** が明記されている

## 認証・署名方式（ED25519）

`openapi.json` に基づく（重要点のみ要約）。

### 必要ヘッダ

- `X-API-KEY`: Base64 encoded verifying key（公開鍵）
- `X-SIGNATURE`: Base64 encoded signature（ED25519 署名）
- `X-TIMESTAMP`: ミリ秒 unix time
- `X-WINDOW`: 有効期限（ms）。デフォルト `5000`、最大 `60000`

※ OpenAPI上は `required: false` のエンドポイントもあるが、AWS Lambda ではセッション認証を前提にできないため **署名付きでの実行を標準** とする。

### 署名対象文字列

1. リクエストボディまたはクエリパラメータの key/value を key の辞書順で並べ、`k=v&k2=v2` 形式にする  
2. `&timestamp=<ts>&window=<window>` を末尾に追加する（windowを省略しても `5000` を追加して署名する）  
3. **instruction type** を先頭に付与する（例: `instruction=<instruction>&...`）

`GET /api/v1/borrowLend/positions` は body/query が無い想定のため、署名対象は以下になる:

- `instruction=borrowLendPositionQuery&timestamp=<ts>&window=<window>`

### キー素材（環境変数として渡す）

- `BACKPACK_API_SECRET_B64`: Base64 の private key seed（32 bytes）
- `BACKPACK_API_KEY_B64` (任意): Base64 の verifying key（公開鍵）
  - 省略時は secret から public を導出して利用する（安全側の利便性）

## Lambda 設計（MVP）

### 入力

- `event`/`context`: 使わない（後続で Schedule / 手動実行などを想定）

### 出力

- 正常時: positions の件数、または主要フィールドをログ出力
- 異常時: 例外を投げて Lambda を失敗させる（後続でリトライ/通知方針を設計）

### ログ

- 署名文字列そのもの・秘密鍵は絶対にログ出力しない
- レスポンスはサイズに注意し、要約（件数など）を基本とする

## エラーハンドリング方針（MVP）

- 400/401/5xx を区別し、レスポンスボディ（JSON）を安全に取り出す
- 署名失敗・時刻ずれが疑われる場合は `timestamp/window` をログに残す（秘密情報は除外）
- 具体的なエラー発生時は **憶測で直さず**、公式ドキュメントと `openapi.json` を再確認し、必要に応じてWeb検索で根拠を集めて対処する（開発ルール準拠）

## テスト方針（t_wada 流のTDD）

- まず「署名文字列生成」「ED25519署名が検証できること」をユニットテストで固定
- 次に API クライアントが期待するヘッダで `/borrowLend/positions` を呼ぶことをHTTPモックで検証
- 次に `MarginAccountSummary` から IMR/MMR(%) を計算できること、レベル別通知とメンション条件が正しく動くことをテストで固定
- 実 API を叩くテストはデフォルトでは行わない（CI/ローカルの安定性のため）。必要なら手動スクリプトで疎通確認する

## 閾値（清算リスク判定）

`/api/v1/capital/collateral` のレスポンス `MarginAccountSummary` には以下が含まれる:

- `netEquity`: 純資産
- `liabilitiesValue`: 負債の名目値
- `imf`: initial margin fraction
- `mmf`: maintenance margin fraction

MVPでは以下で「危険」を判定する（環境変数で調整可能）:

- `IMR% = (liabilitiesValue * imf / netEquity) * 100`
- `MMR% = (liabilitiesValue * mmf / netEquity) * 100`
- `IMR% >= IMR_NOTIFY_MIN_PCT` の場合、IMRのレベル別メッセージを通知
- `MMR% >= MMR_NOTIFY_MIN_PCT` の場合、MMRのレベル別メッセージを通知
- メンション（既定 `@here`）: `IMR% >= DISCORD_MENTION_IMR_PCT` または `MMR% >= DISCORD_MENTION_MMR_PCT`

環境変数:

- `IMR_NOTIFY_MIN_PCT`（既定 `80`）: IMR(%) の通知開始閾値
- `MMR_NOTIFY_MIN_PCT`（既定 `20`）: MMR(%) の通知開始閾値
- `DISCORD_MENTION_TEXT`（既定 `@here`）: メンション文字列（ロールメンション等にも変更可）
- `DISCORD_MENTION_IMR_PCT`（既定 `90`）: このIMR(%)以上でメンション
- `DISCORD_MENTION_MMR_PCT`（既定 `20`）: このMMR(%)以上でメンション

※ `netEquity` が 0 以下の場合は計算できないためエラー扱い（安全側に倒す）。

## 作業状況 / 再開ガイド

日々の作業状況・再開手順・次のTODOは `WORKLOG.md` に集約する。


