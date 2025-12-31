# 作業ログ / 再開ガイド（backpack_lending）

## 現在地（このリポジトリでできること）

- Backpack API（ED25519署名）で以下を **署名付きで取得** できる
  - `GET /api/v1/borrowLend/positions`
  - `GET /api/v1/capital/collateral`（`MarginAccountSummary`）
- `MarginAccountSummary` から **IMR/MMR(%) を計算**し、レベル別メッセージで **Discord Webhook 通知** できる
  - Discord通知は **Embed（カード）** で見やすく表示
  - `IMR>=90` または `MMR>=20` の場合は **メンション**（既定 `@here`）
- ローカルで `pytest` が通る（ネットワーク不要のモック/フェイク中心）
- AWS Lambda ハンドラ: `lambda_function.lambda_handler`

## 仕様の根拠（参照した一次情報）

- Backpackのドキュメント導線（Support）
  - [API & Developer Docs](https://support.backpack.exchange/exchange/api-and-developer-docs)
- `openapi.json` の `info.description`
  - ED25519署名方式、署名文字列の組み立て方、必要ヘッダ（`X-API-KEY`/`X-SIGNATURE`/`X-TIMESTAMP`/`X-WINDOW`）
- `openapi.json` の各 endpoint description
  - `/api/v1/borrowLend/positions` の instruction: `borrowLendPositionQuery`
  - `/api/v1/capital/collateral` の instruction: `collateralQuery`
  - `MarginAccountSummary` の `netEquity` / `liabilitiesValue` / `imf` / `mmf`

## 閾値（通知条件）

- IMR/MMR の計算（MVP）:
  - `IMR% = (liabilitiesValue * imf / netEquity) * 100`
  - `MMR% = (liabilitiesValue * mmf / netEquity) * 100`
- 通知条件（MVP）:
  - `IMR% >= IMR_NOTIFY_MIN_PCT` の場合、IMRのレベル別メッセージ
  - `MMR% >= MMR_NOTIFY_MIN_PCT` の場合、MMRのレベル別メッセージ
  - `IMR% >= DISCORD_MENTION_IMR_PCT` または `MMR% >= DISCORD_MENTION_MMR_PCT` の場合は `DISCORD_MENTION_TEXT` を先頭に付与
- 既定:
  - `IMR_NOTIFY_MIN_PCT=80`
  - `MMR_NOTIFY_MIN_PCT=20`
  - `DISCORD_MENTION_TEXT=@here`
  - `DISCORD_MENTION_IMR_PCT=90`
  - `DISCORD_MENTION_MMR_PCT=20`

実装:
- IMR/MMR計算: `backpack_lending/imr_mmr.py`
- レベル定義: `backpack_lending/alert_levels.py`
- カード（Embed）: `backpack_lending/discord_cards.py`

## 再開手順（ローカル）

### 1) 依存関係インストール

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
```

### 2) テスト実行

```bash
pytest -q
```

### 3) 手動疎通（実アカウントで確認したい場合）

環境変数（最低限）:

- `BACKPACK_API_SECRET_B64`（必須）
- `DISCORD_WEBHOOK_URL`（任意）

Git Bash の例（値は貼らずにローカルで設定してください）:

```bash
export BACKPACK_API_SECRET_B64="(your_base64_secret_seed)"
export BACKPACK_API_KEY_B64="(your_base64_public_key)"   # optional
export DISCORD_WEBHOOK_URL="(your_discord_webhook_url)"  # optional
export IMR_NOTIFY_MIN_PCT="80"                           # optional
export MMR_NOTIFY_MIN_PCT="20"                           # optional
export DISCORD_MENTION_TEXT="@here"                      # optional
export DISCORD_MENTION_IMR_PCT="90"                      # optional
export DISCORD_MENTION_MMR_PCT="20"                      # optional
```

Windows CMD の例:

```bat
set BACKPACK_API_SECRET_B64=(your_base64_secret_seed)
set BACKPACK_API_KEY_B64=(your_base64_public_key)
set DISCORD_WEBHOOK_URL=(your_discord_webhook_url)
set IMR_NOTIFY_MIN_PCT=80
set MMR_NOTIFY_MIN_PCT=20
set DISCORD_MENTION_TEXT=@here
set DISCORD_MENTION_IMR_PCT=90
set DISCORD_MENTION_MMR_PCT=20
python -m scripts.run_positions
```

PowerShell の例:

```powershell
$env:BACKPACK_API_SECRET_B64="(your_base64_secret_seed)"
$env:BACKPACK_API_KEY_B64="(your_base64_public_key)"      # optional
$env:DISCORD_WEBHOOK_URL="(your_discord_webhook_url)"     # optional
$env:IMR_NOTIFY_MIN_PCT="80"                              # optional
$env:MMR_NOTIFY_MIN_PCT="20"                              # optional
$env:DISCORD_MENTION_TEXT="@here"                         # optional
$env:DISCORD_MENTION_IMR_PCT="90"                         # optional
$env:DISCORD_MENTION_MMR_PCT="20"                         # optional
python -m scripts.run_positions
```

実行:

```bash
python scripts/run_positions.py
# もしくは（推奨）
python -m scripts.run_positions
```

### 4) Discord通知の動作確認（テスト）

通知確認だけしたい場合は、**一時的に** 通知開始閾値やメンション閾値を下げて発火させます。

- 通知を確実に出す（例: IMRが80未満でも通知させたい）:
  - `IMR_NOTIFY_MIN_PCT=0`（または十分低い値）
- `@here` を確実に試す（例: 現在IMRが約88%のとき）:
  - `DISCORD_MENTION_IMR_PCT=80`

> 注意: これは疎通確認用です。運用時は既定値（IMR通知80/MMR通知20、メンションIMR90/MMR20）に戻してください。

## 再開手順（AWS Lambda）

- ハンドラ: `lambda_function.lambda_handler`
- Lambda 環境変数:
  - `BACKPACK_API_SECRET_B64`（必須）
  - `BACKPACK_API_KEY_B64`（任意）
  - `DISCORD_WEBHOOK_URL`（任意）
  - `IMR_NOTIFY_MIN_PCT`（任意）
  - `MMR_NOTIFY_MIN_PCT`（任意）
  - `DISCORD_MENTION_TEXT`（任意）
  - `DISCORD_MENTION_IMR_PCT`（任意）
  - `DISCORD_MENTION_MMR_PCT`（任意）

## 実装の入口（どこを見ればよいか）

- **署名**: `backpack_lending/auth.py`
- **APIクライアント**: `backpack_lending/client.py`
- **IMR/MMR計算**: `backpack_lending/imr_mmr.py`
- **レベル定義**: `backpack_lending/alert_levels.py`
- **Discordカード（Embed）**: `backpack_lending/discord_cards.py`
- **Discord通知**: `backpack_lending/discord.py`
- **Lambda統合**: `lambda_function.py`（`run_once` / `lambda_handler`）
- **手動実行**: `scripts/run_positions.py`
- **テスト**: `tests/`

## 既知の注意点（作業を再開する人向け）

- テストのHTTPモックは `respx` ではなく `httpx.MockTransport` を使用している
  - 理由: `httpx` バージョン環境差で `respx` のルート一致が不安定になったため
- パッケージングは未提供（zip/SAM/CDK等は環境依存）
  - まずはローカルで `pytest -q` と `python scripts/run_positions.py` で挙動確認してから進める
- サンプルの環境変数名は `env.example` にもまとめている（値は空のまま）
- 秘密情報（APIキー/seed, Discord webhook URL）は **チャット/Issue/ログに貼らない**
  - 共有してしまった場合は **Backpack側で失効→再発行** する
  - 導線: [API & Developer Docs](https://support.backpack.exchange/exchange/api-and-developer-docs)

## 次のTODO（おすすめの進め方）

- Discord通知の改善
  - 重複抑制（同じ条件で毎回通知しない）
  - レート制限/429対応（Retry-After 等の仕様確認の上で実装）
- リスク判定の精度向上
  - Borrow/Lend position 単位の詳細（ liquidation price 等）を取り込む
  - 通知メッセージに “どの資産の何が危険か” を含める

## 追加検証: 推定清算価格（Borrow/Lend）

`GET /api/v1/borrowLend/position/liquidationPrice` は、`borrow` query に
`BorrowLendExecutePayload`（`quantity/side/symbol`）を base64(JSON) で渡すと
`PositionEstimatedLiquidationPrice`（`liquidationPrice/markPrice`）が返る。

スクリプトで試す場合:

- 単発:
  - `BL_LIQ_SYMBOL`, `BL_LIQ_QUANTITY`（必須）
  - `BL_LIQ_SIDE`（任意: `Borrow` or `Lend`、既定 `Borrow`）
  - `BL_LIQ_INSTRUCTION`（任意、既定 `borrowLendPositionQuery`）
  - `BL_LIQ_INSTRUCTIONS`（任意: カンマ区切りで複数候補を順に試す。例: `borrowLendPositionQuery,borrowLendExecute`）
- positionsから推定して全件:
  - `BL_LIQ_FROM_POSITIONS=1`
  - 注意: positionsレスポンスに side が無いので `netQuantity` の符号から推定する


