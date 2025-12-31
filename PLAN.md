# Plan: Backpack Borrow/Lend 監視 Lambda（MVP: positions をコール）

## 完了条件（今回）

- ローカルで `pytest` が通る
- AWS Lambda ハンドラ（`lambda_handler`）が `GET /api/v1/borrowLend/positions` を **署名付き** で呼べる
- AWS Lambda ハンドラが `GET /api/v1/capital/collateral` を **署名付き** で呼べる
- 閾値に達した場合、Discord Webhook に通知する
- ローカルでも同等に実行できる（例: `python -m ...` or `scripts/...`）
- 作業状況と再開手順がドキュメント化されている（`WORKLOG.md`）

## 実装ステップ

### 設計の確定（根拠合わせ）

- `openapi.json` より
  - 認証方式: ED25519 署名
  - ヘッダ名: `X-API-KEY`, `X-SIGNATURE`, `X-TIMESTAMP`, `X-WINDOW`
  - instruction: `borrowLendPositionQuery`
  - エンドポイント: `GET /api/v1/borrowLend/positions`

### TDD: ユニットテスト → 実装

- **署名文字列生成**
  - 入力: instruction, params/body, timestamp, window
  - 出力: 仕様通りの signing string
- **ED25519 署名**
  - 入力: secret(seed), signing string
  - 出力: base64 signature
  - 公開鍵で検証できること
- **HTTPクライアント**
  - 期待: `GET https://api.backpack.exchange/api/v1/borrowLend/positions`
  - 期待: 上記ヘッダが付く（timestamp/window/api-key/signature）
  - 期待: JSON（配列）を返す

### Lambda ハンドラ

- `lambda_handler(event, context)` でクライアントを呼び出し、件数などをログ出力して返す
- `MarginAccountSummary` から IMR/MMR(%) を計算し、レベル別メッセージで Discord に通知する
- IMR>=90 または MMR>=20 の場合は `@here`（設定可能）でメンションする
- Discord通知は Embed（カード）で見やすく表示する

### ローカル実行

- `.env` は使わず（後続で好みで導入可）、環境変数で設定
- `scripts/run_positions.py` のような手動疎通用スクリプトを用意

## 依存関係（予定）

- HTTP: `httpx`
- Crypto: `cryptography`（ED25519）
- Test: `pytest` + HTTPモック（`respx` など）
 - Discord: Webhook（`httpx` で POST）

## ディレクトリ構成（予定）

- `src/backpack_lending/`:
  - `backpack_auth.py`（署名）
  - `backpack_client.py`（API呼び出し）
  - `config.py`（環境変数）
- `lambda_function.py`（AWS Lambda entry）
- `tests/`（pytest）
- `requirements.txt` / `requirements-dev.txt` / `README.md`


