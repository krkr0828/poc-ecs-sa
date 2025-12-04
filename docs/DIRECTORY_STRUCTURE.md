# プロジェクトディレクトリ構造

本ドキュメントでは、ML Inference API on ECS Fargate プロジェクトのディレクトリ構造とその役割を説明します。

## ルートディレクトリ

```
ml-inference-ecs-fargate/
├── app/                        # アプリケーションソースコード
├── docs/                       # ドキュメント
├── terraform/                  # インフラ定義（IaC）
├── .dockerignore               # Dockerビルド除外設定
├── .gitignore                  # Git除外設定
├── Dockerfile                  # Dockerイメージ定義
└── README.md                   # プロジェクト概要
```

---

## 詳細構造

### `app/`
FastAPIベースの感情分析APIアプリケーション

```
app/
├── main.py                     # FastAPIエントリーポイント
└── requirements.txt            # Python依存関係
```

**主な機能:**
- **`GET /health`**: ヘルスチェックエンドポイント（モデルロード状態確認）
- **`POST /predict`**: 感情分析推論エンドポイント（POSITIVE/NEGATIVEの感情ラベルと信頼度スコアを返却）
- **Hugging Face Transformers**: distilbert-base-uncased-finetuned-sst-2-englishモデルを使用
- **FastAPI + Uvicorn**: 高速Python Webフレームワーク

### `docs/`
プロジェクトドキュメント

```
docs/
├── SETUP_GUIDE.md              # セットアップ手順の詳細ガイド
├── 設計書.md                   # 設計書
├── architecture.drawio         # Draw.io形式のアーキテクチャ図
└── 構成図スクリーンショット.png # アーキテクチャ図（画像）
```

**含まれるドキュメント:**
- **SETUP_GUIDE.md**: プロジェクトの初回セットアップから動作確認までの詳細手順
- **設計書.md**: 詳細なアーキテクチャと設計仕様
- **architecture.drawio**: 編集可能なアーキテクチャ図（Draw.io形式）
- **構成図スクリーンショット.png**: システム構成図（README.mdで参照）

### `terraform/`
インフラストラクチャ定義（Infrastructure as Code）

```
terraform/
├── main.tf                     # メインのリソース定義
├── variables.tf                # 変数定義
├── outputs.tf                  # 出力値定義
└── TERRAFORM_GUIDE.md          # Terraform使用ガイド
```

**主要リソース:**
- **VPC/Subnets**: ネットワーク分離とアクセス制御
- **ECS Fargate**: サーバーレスコンテナ実行環境
- **Application Load Balancer (ALB)**: HTTP負荷分散とヘルスチェック
- **ECR (Elastic Container Registry)**: Dockerイメージの保存・管理
- **Security Groups**: ファイアウォールルール
- **IAM**: 最小権限に基づくロール設計
- **Application Auto Scaling**: CPU使用率ベースの自動スケーリング（70%閾値、タスク数1〜3個）
- **CloudWatch Logs/Metrics**: ログ集約とメトリクス監視

**ドキュメント:**
- **TERRAFORM_GUIDE.md**: Terraformのデプロイ手順、変数設定、トラブルシューティング

---

## ルートレベルの設定ファイル

### `Dockerfile`
FastAPIアプリケーションをコンテナ化するための定義ファイル

**用途:**
- Python 3.12ベースイメージを使用
- 依存関係のインストール（requirements.txt）
- Uvicornサーバーの起動設定
- ECRにプッシュされ、ECS Fargateで実行

### `.dockerignore`
Dockerビルド時に除外するファイル・ディレクトリの指定

**用途:**
- ビルドコンテキストのサイズを削減
- 不要なファイルのコンテナへの混入を防止

### `.gitignore`
バージョン管理から除外するファイル・ディレクトリの指定

**主な除外対象:**
- Python実行ファイル（`__pycache__/`, `*.pyc`）
- 仮想環境（`venv/`, `.venv/`）
- 環境変数ファイル（`.env`, `.env.local`）
- Terraformキャッシュ・状態ファイル（`terraform/.terraform/`, `*.tfstate`）
- IDE設定（`.vscode/`, `.idea/`）
- OSファイル（`.DS_Store`, `Thumbs.db`）
- Claude Code設定（`.claude/`）

---

## 注意事項

- 機密情報（AWSクレデンシャルなど）は `.env` ファイルに記載し、`.gitignore` で除外してください
- Terraform状態ファイル（`*.tfstate`）は機密情報を含むため、必ず `.gitignore` で除外してください
- ビルド成果物やキャッシュファイルは `.gitignore` で除外されています
