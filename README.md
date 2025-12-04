# ML Inference API on ECS Fargate ― 感情分析を題材とした本番想定コンテナオーケストレーションPoC

## 🚀 エグゼクティブサマリー ＆ 主要技術成果

本PoCでは、FastAPI で実装した感情分析（Sentiment Analysis）API を AWS ECS Fargate 上にデプロイし、ML 推論 API の本番運用を想定したコンテナ基盤を構築しました。コンテナオーケストレーション、Auto Scaling、監視・ログといった MLOps 基盤の要素を一通り実装・検証しています。

Terraform による IaC 管理、CPU 使用率ベースの Auto Scaling、CloudWatch Logs / Metrics による可視化を組み合わせることで、同様の構成を他の ML 推論 API にも適用可能な、再現性の高い基盤パターンとして整理しています。

| 観点 | 実装内容 |
| :--- | :--- |
| **IaCによる再現性** | VPC / ECS / ALB / IAM など28個のAWSリソースをTerraformでコード化し、約5分で再構築が可能。 |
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
        （具体的な閾値は自動計算）

【監視・ログ】
CloudWatch Logs
├── アプリケーション起動ログ
├── リクエスト/レスポンスログ
└── エラーログ
```

---

### 📸 動作証跡

実装時の動作確認やデプロイ結果は、以下のドキュメントに記載しています：

- **[DEPLOYMENT_RESULTS.md](./docs/DEPLOYMENT_RESULTS.md)** - デプロイ結果サマリー（インフラ情報、テスト結果、Auto Scaling検証）
- **[TEST_EVIDENCE.md](./docs/TEST_EVIDENCE.md)** - 詳細なテスト証跡（エンドポイントテスト、負荷テスト、Auto Scaling検証ログ）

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

本PoCでは、以下の観点を意識して構成を組んでいます。

### ECS Fargateによるサーバーレスコンテナ運用
- 設計判断：ML 推論 API は負荷変動が大きく、インフラ管理コストも抑えたい用途のため、EC2 管理が不要な Fargate を採用。
- awsvpc ネットワークモードで各タスクに専用 ENI を割り当て、Security Group ベースでタスク単位の通信制御が可能な構成を検証。
- FastAPI + Hugging Face Transformers（distilbert）の感情分析 API をコンテナ化し、ALB 経由で `/predict`（推論）・`/health`（ヘルスチェック）を外部公開。

### Terraformによるインフラ自動化とAuto Scaling
- VPC / Subnet / Security Group / IAM Role / ECS / ALB など主要リソースを Terraform でコード化し、`terraform apply/destroy` による環境の再構築・クリーンアップを可能にしました。
- `variables.tf` にリージョンやプレフィックスを切り出し、検証環境と本番相当環境の双方で再利用しやすい構成としています。

### Auto Scalingによる負荷対応
- Target Tracking Scaling Policy を使用し、CPU 使用率 70% を目標値としてタスク数を 1〜3 の範囲で自動調整するよう設計。
- 負荷テストにより、CPU 使用率が 70% を超過した際にタスクが 1 → 2 に自動増加するスケールアウト挙動を検証済み。
- Scale-out 60 秒 / Scale-in 180 秒の非対称なクールダウン期間を設定し、短時間のスパイクで頻繁にスケールしないよう調整。

### 監視・ログ設計
- CloudWatch Logs にアプリケーションログを集約し、リクエストログ・エラーログを一元管理できるように実装。
- Container Insights を有効化し、ECS クラスターの CPU / メモリ / ネットワークなどのメトリクスを時系列で可視化。
- ALB Target Group のヘルスチェック結果をもとに、異常なタスクを自動で切り離し、新しいタスクにトラフィックを切り替える挙動を確認。

### セキュリティ設計
- IAM ロールには、ECR からのイメージ取得や CloudWatch Logs への書き込みなど、タスク実行に必要な権限のみに絞って付与。
- Security Group では「インターネット → ALB（80/TCP）」「ALB → ECS タスク（コンテナポート）」のみ許可し、不要な経路を持たないシンプルなネットワーク境界を構成。
- 本PoCではパブリックサブネット構成としつつ、Private Subnet + NAT / VPC エンドポイントへの移行も見据えた設計としています。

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
- **Blue/Green Deployment**: ECSのデプロイメント戦略をBlue/Greenに変更し、ダウンタイムゼロを実現

---