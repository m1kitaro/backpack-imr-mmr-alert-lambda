# backpack_lending

Backpack Exchange の Borrow/Lend ポジションを取得し、（後続で）清算リスクがある場合に Discord へ通知する AWS Lambda 用スクリプト。

まずは `GET /api/v1/borrowLend/positions` を **ED25519署名付きでコール** できる状態にします。

## 事前準備（Backpack 側）

- API Key（公開鍵 / verifying key）と Secret（private key seed）を作成
- `openapi.json` の記載どおり、ED25519 keypair を使用
- APIキー発行/導線: [API & Developer Docs](https://support.backpack.exchange/exchange/api-and-developer-docs)

## セキュリティ注意

- `BACKPACK_API_SECRET_B64` / `DISCORD_WEBHOOK_URL` のような秘密情報は **チャットやドキュメントに貼らず**、環境変数やAWS Secrets Manager等で管理してください。

## 環境変数

- `BACKPACK_API_SECRET_B64` (**必須**): Base64 の ED25519 private key seed（32 bytes）
- `BACKPACK_API_KEY_B64` (任意): Base64 の verifying key（公開鍵）。省略時は secret から導出
- `BACKPACK_BASE_URL` (任意): 既定 `https://api.backpack.exchange`
- `BACKPACK_WINDOW_MS` (任意): 既定 `5000`
- `IMR_NOTIFY_MIN_PCT` (任意): 既定 `80`。IMR(%) がこの値以上で通知（レベル別メッセージ）
- `MMR_NOTIFY_MIN_PCT` (任意): 既定 `20`。MMR(%) がこの値以上で通知（レベル別メッセージ）
- `DISCORD_MENTION_TEXT` (任意): 既定 `@here`。IMR>=90 または MMR>=20 の場合に先頭へ付与
- `DISCORD_MENTION_IMR_PCT` (任意): 既定 `90`。このIMR(%)以上でメンション
- `DISCORD_MENTION_MMR_PCT` (任意): 既定 `20`。このMMR(%)以上でメンション
- `DISCORD_WEBHOOK_URL` (任意): 設定されていて閾値超過時のみ通知（未設定なら通知せずログのみ）
- 変数名の一覧（値は空）: `env.example`

## ローカル実行

依存関係を入れて実行:

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python scripts/run_positions.py
# もしくは（推奨）
python -m scripts.run_positions
```

## テスト

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
pytest -q
```

## AWS Lambda

- ハンドラ: `lambda_function.lambda_handler`
- デプロイ方法は環境により異なるため、まずはローカルテストで疎通確認した上で zip / SAM / CDK 等でパッケージングしてください。
- 手順詳細: `DEPLOY.md`

## 作業状況 / 再開

途中から作業を再開できるように、作業ログと再開手順を `WORKLOG.md` にまとめています。


