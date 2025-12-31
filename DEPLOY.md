# AWS Lambda デプロイ手順

このプロジェクトは `lambda_function.lambda_handler` を AWS Lambda として動かします。

## 事前確認（重要）

- 秘密情報（Backpack API seed / Discord Webhook URL）は **チャットやコードに貼らず**、AWS Lambda の環境変数 or AWS Secrets Manager で管理してください。
- Backpack の API キー発行/導線: [API & Developer Docs](https://support.backpack.exchange/exchange/api-and-developer-docs)

## Lambda に設定する環境変数

必須:

- `BACKPACK_API_SECRET_B64`

任意:

- `BACKPACK_API_KEY_B64`
- `DISCORD_WEBHOOK_URL`
- `BACKPACK_BASE_URL`（既定 `https://api.backpack.exchange`）
- `BACKPACK_WINDOW_MS`（既定 `5000`）

通知・メンション（既定値）:

- `IMR_NOTIFY_MIN_PCT=80`
- `MMR_NOTIFY_MIN_PCT=20`
- `DISCORD_MENTION_TEXT=@here`
- `DISCORD_MENTION_IMR_PCT=90`
- `DISCORD_MENTION_MMR_PCT=20`

## 方法A: AWS SAM（推奨：依存関係のビルドが確実）

### 前提

- Docker が使える（`sam build --use-container` に必要）
- AWS SAM CLI をインストール済み
- AWS CLI の認証が済んでいる（`sam deploy` を使う場合）

### 0) 前提の入れ方（Windows）

#### A. AWS CLI を使えるようにする（認証まで）

- AWS 側で「アクセスキー」を持つ IAM ユーザー、または IAM Identity Center(SSO) を準備します
- ローカルに AWS CLI をインストールします
- 認証情報を設定します（アクセスキー方式の例）:

```bash
aws configure
```

最後に以下が通ることを確認します:

```bash
aws sts get-caller-identity
```

#### B. AWS SAM CLI をインストール

AWS公式の手順に従って SAM CLI をインストールします:

- 参照: [AWS SAM CLI のインストール](https://docs.aws.amazon.com/ja_jp/serverless-application-model/latest/developerguide/install-sam-cli.html)

インストール後に確認:

```bash
sam --version
```

#### C. Docker をインストールして起動

`sam build --use-container` でコンテナビルドするため Docker が必要です。

起動確認:

```bash
docker --version
```

### 1) ビルド

```bash
sam build --use-container
```

### 2) デプロイ（初回）

```bash
sam deploy --guided
```

対話で以下を指定します:

- Stack Name（例: `backpack-margin-alert`）
- Region
- Confirm changeset: `Y`
- Allow IAM role creation: `Y`
- Parameters（環境変数にしたい値は、デプロイ後にLambda側で設定してもOK）

SAM デプロイの公式手順（`--guided` の意味や `samconfig.toml` 保存）:

- 参照: [AWS SAM CLI の deploy 概要](https://docs.aws.amazon.com/ja_jp/serverless-application-model/latest/developerguide/using-sam-cli-deploy.html)

### 3) 環境変数を設定

SAMでデプロイした関数に対して、Lambdaコンソールで環境変数を設定してください。

### 4) 手動実行で動作確認

Lambdaコンソールの「テスト」から実行し、CloudWatch Logs にエラーが無いことと、
（閾値超過時は）Discordに通知が来ることを確認します。

## 方法B: ZIPアップロード（最短）

`cryptography` を含むため、**Windowsでそのまま `pip install -t` してZIP**すると
Lambda（Linux）で動かないことがあります。確実にやるなら方法A（SAM）を推奨します。

どうしてもZIPでやる場合は、Linux環境（WSL2 や Linux VM）で以下を実施してください:

1. 作業ディレクトリ作成
2. `pip install -r requirements.txt -t package/`
3. `package/` に `backpack_lending/` と `lambda_function.py` をコピー
4. `package/` をZIP
5. LambdaコンソールからZIPアップロード

### WindowsでZIPデプロイする（AWS CLI/SAM不要、DockerだけでOK）

この手順は **LambdaコンソールにZIPをアップロード**する前提です（AWS CLI不要）。
`_cffi_backend` のようなエラーを避けるため、依存関係は **Amazon Linux相当のDockerコンテナで作成**します。

#### 1) Docker Desktop をインストール

- Windowsに Docker Desktop をインストールして起動してください（設定は既定でOK）

#### 2) ZIPをビルド

Git Bash（またはWSL）で、リポジトリ直下から:

```bash
bash scripts/build_lambda_zip.sh
```

または PowerShell で:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build_lambda_zip.ps1
```

生成物:

- `function.zip`（リポジトリ直下）

#### 3) LambdaコンソールへZIPアップロード

- コード: `function.zip` をアップロード
- Runtime: **Python 3.12**
- Architecture: **x86_64**
- Handler: `lambda_function.lambda_handler`

#### 4) 環境変数を設定してテスト

必須:
- `BACKPACK_API_SECRET_B64`

任意:
- `DISCORD_WEBHOOK_URL`
- `BACKPACK_API_KEY_B64`
- 通知・メンション閾値（`env.example` / `README.md` 参照）

## 定期実行（EventBridge Schedule）

ポーリングしたい場合は EventBridge のスケジュールルールで Lambda を定期実行します。

### 15分間隔（おすすめ）

- スケジュール式: `rate(15 minutes)`

SAMで管理する場合は `template.yaml` の `Events` に以下を入れればOKです（本リポジトリは設定済み）:

```yaml
Events:
  Every15Minutes:
    Type: Schedule
    Properties:
      Schedule: rate(15 minutes)
      Enabled: true
```

cronで書く場合は例として以下でも「15分ごと」になります:

- `cron(0/15 * * * ? *)`

## トラブルシュート

### `Unable to import module 'lambda_function': No module named 'lambda_function'`

これは **Handler設定** と **ZIP内のファイル配置** が一致していない時に起きやすいエラーです。
（Pythonの import module error の一般的な原因・対処は AWS のナレッジベースを参照）

- 参照: AWS re:Post「ImportModuleError の対処（Python）」  
  `https://repost.aws/ja/knowledge-center/lambda-import-module-error-python`

#### 1) Lambda の Handler を確認

Lambda コンソール → 関数 → Runtime settings:

- Handler が `lambda_function.lambda_handler` になっているか確認

#### 2) ZIP のトップ階層に `lambda_function.py` があるか確認

ZIPの「一番上（トップ階層）」に **`lambda_function.py`** が存在しないと、
`lambda_function` モジュールとして import できません。

Windows PowerShell 例（ZIPの中身一覧）:

```powershell
tar -tf function.zip | Select-String "lambda_function.py"
```

期待するのは、パスが `lambda_function.py`（トップ階層）であることです。
もし `backpack_lending/lambda_function.py` のように「一段深い」場合は、
Handler もそれに合わせて変更する必要があります。

#### 3) SAM を使っている場合の確認

`sam build --use-container` の後に、ビルド成果物内に `lambda_function.py` が含まれることを確認します:

```bash
ls -la .aws-sam/build/BackpackMarginAlertFunction/
```

そこに `lambda_function.py` があれば、`sam deploy` で正しく反映されます。

#### 4) それでも解決しない場合

CloudWatch Logs の有無や実行ロール（`AWSLambdaBasicExecutionRole`）も確認してください。
（公式のトラブルシュート参照）

- 参照: AWS Lambda トラブルシューティング  
  `https://docs.aws.amazon.com/ja_jp/lambda/latest/dg/troubleshooting-execution.html`

### `No module named '_cffi_backend'`

これは `cryptography` が内部で使う `cffi` の **ネイティブ拡張**が、Lambda 実行環境（Amazon Linux / アーキテクチャ / Pythonバージョン）と一致していない時に起きます。
Windows/macOS で作った依存関係ZIPをそのまま上げると発生しがちです。

AWSの一次情報として、ImportModuleError の代表原因に「依存関係の同梱不足」や「実行環境差（OS/ランタイム差）」が挙げられています:

- 参照: AWS re:Post「Lambda Python で『モジュールをインポートできません』を解決」  
  `https://repost.aws/ja/knowledge-center/lambda-import-module-error-python`
- 参照: AWS公式「デプロイの問題のトラブルシューティング」  
  `https://docs.aws.amazon.com/ja_jp/lambda/latest/dg/troubleshooting-deployment.html`

#### 解決策（推奨）

**SAM（`sam build --use-container`）でビルド**してください。これで Amazon Linux 向けの依存関係が揃います。

#### 解決策（ZIP継続したい場合）

Dockerで Lambda 相当のビルド環境を使って `pip install -t` し、`package/` の **中身をZIP**します。

例（Python 3.12 / x86_64 を想定）:

```bash
rm -rf package function.zip
mkdir package

docker run --rm -v "$PWD":/var/task public.ecr.aws/sam/build-python3.12:latest \
  bash -lc "pip install -r requirements.txt -t package"

cp -r backpack_lending lambda_function.py package/
(cd package && zip -r ../function.zip .)
```

そして Lambda 側で以下を確認してください:

- Runtime: Python 3.12（例）
- Architecture: x86_64（ビルドしたものと一致）
- Handler: `lambda_function.lambda_handler`


