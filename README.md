# ML Inference API on ECS Fargate ― 感情分析を題材とした本番想定コンテナオーケストレーションPoC

## 🚀 エグゼクティブサマリー ＆ 主要技術成果

本PoCでは、FastAPI で実装した感情分析（Sentiment Analysis）API を AWS ECS Fargate 上にデプロイし、ML 推論 API の本番運用を想定したコンテナ基盤を構築しました。コンテナオーケストレーション、Auto Scaling、監視・ログといった MLOps 基盤の要素を一通り実装・検証しました。

Terraform による IaC 管理、CPU 使用率ベースの Auto Scaling、CloudWatch Logs / Metrics による可視化を組み合わせることで、同様の構成を他の ML 推論 API にも適用可能な、再現性の高い基盤パターンとして整理しています。

| 観点 | 実装内容 |
| :--- | :--- |
| **IaCによる再現性** | VPC / ECS / ALB / IAM など主要なAWSリソースをTerraformでコード化し、約5分で再構築が可能。 |
| **ECS Fargate 上の ML 推論 API** | FastAPI + Hugging Face Transformers（distilbert-base-uncased-finetuned-sst-2-english）の感情分析 API を ECS Fargate 上で稼働させ、ALB 経由で外部公開。 |
| **Auto Scaling と自己復旧** | CPU 使用率に基づく Auto Scaling Policy により負荷に応じてタスク数を自動調整し、タスク異常時にはサービスが自動復旧。 |
| **監視・セキュリティ基盤** | CloudWatch Logs / Metrics / Container Insights でログとメトリクスを一元管理し、IAM ロールと Security Group で最小権限・最小範囲のアクセス制御。 |

---

## 🎯 PoCの背景と目的

本PoCは、ML / MLOps 基盤における推論 API 運用の実践的なアーキテクチャパターンを検証するために構築しました。モデル開発そのものではなく、インフラ構成・コンテナオーケストレーション・Auto Scaling・監視といった基盤エンジニアリングの観点にフォーカスしています。

---

## 🛠 システム概要

本PoCで構築したシステムは、FastAPIベースの感情分析APIをECS Fargate上で動作させ、Application Load Balancer（ALB）経由でHTTPリクエストを受け付けるML推論基盤です。

### **主要エンドポイント**

1. **GET /health** - ヘルスチェックエンドポイント
   - モデルのロード状態とシステムステータスを返却
   - ALBのTarget Groupがこのエンドポイントを定期的に監視

2. **POST /predict** - 感情分析推論エンドポイント
   - リクエストボディでテキストを受け取り、POSITIVE/NEGATIVEの感情ラベルと信頼度スコアを返却
   - Hugging Face transformersのdistilbertモデルを使用

### **アーキテクチャ図**

![構成図](./docs/構成図スクリーンショット.png)

*Draw.ioファイル: [architecture.drawio](./docs/architecture.drawio)*

### **処理フロー**

```
【ユーザー操作】
HTTPリクエスト
│
├── GET /health
│   └── FastAPI (ECS Task)
│       ├── モデルロード状態確認
│       └── ステータスレスポンス返却
│
└── POST /predict
    └── FastAPI (ECS Task)
        ├── リクエスト受信
        ├── distilbert推論実行
        ├── 感情ラベル + 信頼度スコア計算
        └── JSONレスポンス返却

【Auto Scaling】
CloudWatch Metrics (CPU使用率)
│
├── CPU使用率が目標値（70%）を上回る
│   └── Target Tracking Policy
│       └── タスク数 +1 (最大3)
│
└── CPU使用率が目標値（70%）を下回る
    └── Target Tracking Policy
        └── タスク数 -1 (最小1)

【監視・ログ】
CloudWatch Logs
├── アプリケーション起動ログ
├── リクエスト/レスポンスログ
└── エラーログ
```

---

### 📸 動作証跡

実装時の動作確認やデプロイ結果のスクリーンショット等の証跡は、[docs/証跡](./docs/証跡) ディレクトリに格納しています。

---

## ✨ 技術スタックと主要機能

### **インフラ（IaC）**
- **Terraform**: AWSインフラをコードで定義・管理
  - 詳細は **[TERRAFORM_GUIDE.md](./terraform/TERRAFORM_GUIDE.md)** を参照

### **AWSサービス**
- **ECS Fargate**: サーバーレスコンテナ実行環境
- **Application Load Balancer (ALB)**: HTTP負荷分散とヘルスチェック
- **ECR (Elastic Container Registry)**: Dockerイメージの保存・管理
- **VPC/Subnets/Security Groups**: ネットワーク分離とアクセス制御
- **Application Auto Scaling**: CPU使用率ベースの自動スケーリング
- **CloudWatch Logs/Metrics**: ログ集約とメトリクス監視
- **IAM**: 最小権限に基づくロール設計

### **アプリケーション**
- **FastAPI + Uvicorn**: 高速Python Webフレームワーク
- **Hugging Face Transformers**: 事前学習済みモデルによる感情分析
- **PyTorch**: ディープラーニングフレームワーク

詳細なアーキテクチャと設計仕様は **[設計書.md](./docs/設計書.md)** を参照してください。

---

## 🔧 実装時の技術課題と解決策

### **1. メモリ不足によるタスク起動失敗**
- **課題**: 初期設定の512 MBメモリでは、distilbertモデルのロード時にOOM（Out of Memory）エラーが発生。
- **原因と解決**: distilbertモデル（約260MB）+ transformersライブラリ + PyTorchバックエンドの合計メモリフットプリントが512 MBを超過。Fargate タスクメモリを1024 MB（1 GB）に増加し、安定動作を実現しました。

### **2. Health Check Grace Periodの調整**
- **課題**: タスク起動後、モデルロードに約150秒かかるため、初期設定の60秒では health check に失敗し、タスクが繰り返し再起動。
- **原因と解決**: Hugging Faceからのモデルダウンロード（初回起動時）に時間がかかっていました。Health Check Grace Periodを180秒に延長し、モデルロード完了を待ってからヘルスチェックを開始するよう調整しました。

### **3. Security Groupの循環依存エラー**
- **課題**: Terraform実行時、ALBとECSのSecurity Groupが相互参照し、循環依存エラーが発生。
- **原因と解決**: Security Group本体とルールを同一リソースで定義していたため、Terraformが依存関係を解決できませんでした。Security GroupリソースとSecurity Group Ruleリソースを分離し、依存関係を明示的に制御することで解決しました。

---

## 💡 実装のポイント

### ECS Fargateによるサーバーレスコンテナ運用
- ML推論APIの負荷変動と運用コスト削減を考慮し、EC2管理が不要なFargateを採用。FastAPI + Hugging Face Transformers（distilbert）のコンテナを稼働させました。
- awsvpcネットワークモードで各タスクに専用ENIを割り当て、Security Groupによるタスク単位の通信制御を実現。ALB経由で `/predict`（推論）を外部公開しました。

### Terraformによるインフラ自動化とAuto Scaling
- VPC / Subnet / Security Group / IAM Role / ECS / ALB など主要リソースをTerraformでコード化し、`terraform apply/destroy`による環境の再構築・破棄を可能にしました。
- `variables.tf`でリージョンやプレフィックスを変数化し、検証環境と本番環境の双方で再利用可能な構成としています。

### Auto Scalingによる負荷対応
- Target Tracking Scaling Policyを採用し、CPU使用率を指標としてタスク数を1〜3の範囲で自動調整する設計としました。
- Scale-out / Scale-inのクールダウン時間を非対称に設定（60秒 / 180秒）し、短時間のスパイクによる過度なスケーリングを防止しています。

### 監視・ログ設計
- CloudWatch Logsにアプリケーションログを集約し、リクエストログ・エラーログの一元管理を実現しました。
- Container InsightsとALBヘルスチェックを組み合わせ、ECSクラスターのリソース利用状況とタスク健全性を可視化。異常タスクの自動切り離し・置き換えを可能にしています。

### セキュリティ設計
- IAMロールには、ECRからのイメージ取得やCloudWatch Logsへの書き込みなど、タスク実行に必要な最小権限のみを付与しました。
- Security Groupでは「インターネット → ALB（80/TCP）」「ALB → ECSタスク（コンテナポート）」のみを許可し、シンプルなネットワーク境界を構成。将来的なPrivate Subnet化（NAT / VPCエンドポイント追加）にも対応可能な設計としています。

---

## 📚 セットアップ手順

プロジェクトの初回セットアップから動作確認まで、詳細な手順は以下のドキュメントを参照してください：

### 📖 [SETUP_GUIDE.md](./docs/SETUP_GUIDE.md)

---

### 🔍 プロジェクト構造

プロジェクトの詳細なディレクトリ構造については、[docs/DIRECTORY_STRUCTURE.md](./docs/DIRECTORY_STRUCTURE.md) を参照してください。

---

## 📝 本番環境で追加すべき要素

本PoCでは、ML 推論 API 基盤の中核となる部分にフォーカスしており、以下の機能はスコープ外としています。本番環境では要件に応じて、これらを追加実装する想定です：

- **CI/CD パイプライン**: GitHub ActionsでDockerイメージビルド・ECRプッシュ・ECSデプロイを自動化
- **HTTPS化**: ALBにACM証明書を適用し、HTTPSエンドポイントを提供
- **CloudWatch Alarms**: CPU/メモリだけでなく、ALB レイテンシや 5xx 率、リクエスト数などアプリ指標を監視し、アラートを設定
- **Blue/Green Deployment**: ECSのデプロイメント戦略をBlue/Greenに変更し、デプロイ時のダウンタイムを最小化

---