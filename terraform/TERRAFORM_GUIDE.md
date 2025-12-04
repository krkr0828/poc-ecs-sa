# Terraformディレクトリ説明

このドキュメントでは、`terraform/`ディレクトリ配下のファイル構成と各ファイルの役割、記載内容について説明します。

---

## 📁 ディレクトリ構造

```
terraform/
├── main.tf                # メインのリソース定義ファイル（406行）
├── variables.tf           # 変数定義ファイル（77行）
├── outputs.tf             # 出力値定義ファイル（24行）
├── .terraform/            # Terraformプロバイダーキャッシュディレクトリ（自動生成）
└── .terraform.lock.hcl    # 依存関係ロックファイル（自動生成）
```

---

## 📄 各ファイルの役割と内容

### 1. `main.tf` - メインリソース定義ファイル（406行）

**役割**: プロジェクトで使用するすべてのAWSリソースを定義する中核ファイルです。

#### 記載内容

このファイルは以下のセクションで構成されています：

#### 1-1. Terraform設定とプロバイダー設定（1-13行）

```hcl
terraform {
  required_version = ">= 1.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}
```

**内容**:
- Terraformの最小バージョン要件（>= 1.0）
- AWS プロバイダーのバージョン指定（~> 5.0）
- AWSリージョンの設定（variables.tfから参照）

---

#### 1-2. ネットワーク関連リソース（15-67行）

| リソース | リソース名 | 説明 |
|---------|----------|------|
| `aws_vpc` | main | VPC (10.0.0.0/16) |
| `aws_internet_gateway` | main | インターネットゲートウェイ |
| `aws_subnet` | public | パブリックサブネット（2つのAZ） |
| `aws_route_table` | public | ルートテーブル（0.0.0.0/0 → IGW） |
| `aws_route_table_association` | public | サブネットとルートテーブルの関連付け |

**目的**: ECSタスクとALBが通信するためのネットワーク基盤を構築

---

#### 1-3. Security Group関連リソース（69-131行）

| リソース | リソース名 | 説明 |
|---------|----------|------|
| `aws_security_group` | alb | ALB用セキュリティグループ |
| `aws_security_group` | ecs | ECSタスク用セキュリティグループ |
| `aws_security_group_rule` | alb_ingress_http | ALB: インターネットからHTTP (80) 受付 |
| `aws_security_group_rule` | alb_egress_all | ALB: 全ての送信を許可 |
| `aws_security_group_rule` | ecs_ingress_from_alb | ECS: ALBからコンテナポート (8080) 受付 |
| `aws_security_group_rule` | ecs_egress_https | ECS: HTTPS (443) でECR/Hugging Faceアクセス |

**目的**: 最小権限の原則に基づいたネットワークアクセス制御

**設計のポイント**:
- Security GroupとRuleを分離してTerraformの循環依存を回避
- ECSの送信ルールをHTTPS (443) のみに制限（最小権限）

---

#### 1-4. ECR（コンテナレジストリ）関連（133-165行）

| リソース | リソース名 | 説明 |
|---------|----------|------|
| `aws_ecr_repository` | main | Dockerイメージを保存するECRリポジトリ |
| `aws_ecr_lifecycle_policy` | main | 最新5イメージのみ保持するライフサイクルポリシー |

**目的**: Dockerイメージの保存と管理

**設定内容**:
- Image Scanning: 有効（脆弱性スキャン）
- Image Tag Mutability: MUTABLE（同じタグで上書き可能）
- Lifecycle Policy: 古いイメージを自動削除してストレージコスト削減

---

#### 1-5. CloudWatch Logs（167-175行）

| リソース | リソース名 | 説明 |
|---------|----------|------|
| `aws_cloudwatch_log_group` | ecs | ECSタスクのログを集約するロググループ |

**設定内容**:
- Log Group名: `/ecs/ml-inference-api`
- 保持期間: 7日間

**目的**: アプリケーションログの集約管理

---

#### 1-6. IAM（権限管理）関連（177-240行）

| リソース | リソース名 | 説明 |
|---------|----------|------|
| `aws_iam_role` | ecs_task_execution | タスク実行ロール（ECRプル、ログ書き込み） |
| `aws_iam_role_policy_attachment` | ecs_task_execution | AWS管理ポリシーのアタッチ |
| `aws_iam_role` | ecs_task | タスクロール（アプリケーション実行時の権限） |
| `aws_iam_role_policy` | ecs_task_logs | CloudWatch Logsへの書き込み権限 |

**2つのロールの違い**:

| ロール | 使用タイミング | 権限内容 |
|-------|------------|---------|
| **Task Execution Role** | コンテナ起動時 | ECRからイメージをプル、CloudWatchにログを書き込み |
| **Task Role** | コンテナ実行中 | アプリケーションがAWSサービスにアクセスする権限 |

---

#### 1-7. Application Load Balancer（ALB）関連（242-290行）

| リソース | リソース名 | 説明 |
|---------|----------|------|
| `aws_lb` | main | インターネットフェイシングのALB |
| `aws_lb_target_group` | main | ECSタスクを登録するターゲットグループ |
| `aws_lb_listener` | main | HTTP (80) リスナー |

**Target Groupの設定**:
- Target Type: `ip`（ECS awsvpcモード用）
- Health Check Path: `/health`
- Health Check間隔: 30秒
- Healthy Threshold: 2回連続成功
- Unhealthy Threshold: 3回連続失敗
- Deregistration Delay: 30秒（タスク停止時の待機時間）

---

#### 1-8. ECS（コンテナオーケストレーション）関連（292-378行）

| リソース | リソース名 | 説明 |
|---------|----------|------|
| `aws_ecs_cluster` | main | ECSクラスター（Container Insights有効） |
| `aws_ecs_task_definition` | main | タスク定義（コンテナ仕様） |
| `aws_ecs_service` | main | ECSサービス（タスク管理） |

**Task Definitionの主要設定**:
- Family: `ml-inference-task`
- Network Mode: `awsvpc`（各タスクに専用ENI）
- Launch Type: `FARGATE`（サーバーレス）
- CPU: 256 units (0.25 vCPU)
- Memory: 1024 MB (1 GB)
- Container Image: ECRリポジトリURL（variables.tfの`container_image`が空の場合は`<ECR_REPO>:latest`を自動使用）
- Container Port: 8080
- Log Driver: `awslogs`（CloudWatch Logs連携）

**ECS Serviceの主要設定**:
- Desired Count: 1（初期タスク数）
- Network Configuration: パブリックサブネット、パブリックIP割り当て
- Load Balancer: ALB Target Groupと連携
- Health Check Grace Period: 180秒（モデルロード時間を考慮）
- Deployment Circuit Breaker: 有効（デプロイ失敗時の自動ロールバック）

---

#### 1-9. Auto Scaling関連（380-406行）

| リソース | リソース名 | 説明 |
|---------|----------|------|
| `aws_appautoscaling_target` | ecs | Auto Scalingターゲット設定 |
| `aws_appautoscaling_policy` | ecs_cpu | CPU使用率ベースのスケーリングポリシー |

**Auto Scalingの設定**:
- Scalable Dimension: `ecs:service:DesiredCount`
- Min Capacity: 1タスク
- Max Capacity: 3タスク
- Target Value: 70% CPU使用率
- Scale-out Cooldown: 60秒
- Scale-in Cooldown: 180秒
- Policy Type: `TargetTrackingScaling`

**動作**:
- CPU使用率が目標値（70%）を上回ると、タスクを1つ追加（最大値未満の場合）
- CPU使用率が目標値（70%）を下回ると、タスクを1つ削除（最小値超の場合）
  - Target Tracking Scalingにより、スケールインの具体的な閾値は自動的に計算されます
- 頻繁なスケーリングを防ぐため、非対称なクールダウン期間を設定（スケールアウト60秒、スケールイン180秒）

---

### 2. `variables.tf` - 変数定義ファイル（77行）

**役割**: Terraformコードで使用する変数を定義し、デフォルト値を設定します。これにより、同じコードを異なる環境や設定で再利用できます。

#### 定義されている変数一覧

| 変数名 | 型 | デフォルト値 | 説明 |
|-------|-----|-----------|------|
| `aws_region` | string | `"ap-northeast-1"` | AWSリージョン（東京） |
| `project_name` | string | `"ml-inference"` | プロジェクト名（リソース名のプレフィックス） |
| `vpc_cidr` | string | `"10.0.0.0/16"` | VPC CIDRブロック |
| `public_subnet_cidrs` | list(string) | `["10.0.1.0/24", "10.0.2.0/24"]` | パブリックサブネットのCIDR（2つのAZ） |
| `availability_zones` | list(string) | `["ap-northeast-1a", "ap-northeast-1c"]` | アベイラビリティゾーン |
| `container_image` | string | `""` | ECRのコンテナイメージURI（空の場合は自動的に`<ECR_REPO>:latest`を使用） |
| `container_port` | number | `8080` | コンテナが待ち受けるポート |
| `task_cpu` | string | `"256"` | タスクCPUユニット（0.25 vCPU） |
| `task_memory` | string | `"1024"` | タスクメモリ（1 GB） |
| `desired_count` | number | `1` | 初期タスク数 |
| `min_capacity` | number | `1` | Auto Scalingの最小タスク数 |
| `max_capacity` | number | `3` | Auto Scalingの最大タスク数 |
| `target_cpu_utilization` | number | `70` | Auto ScalingのターゲットCPU使用率（%） |

#### 変数の使い方

**1. デフォルト値を使用する場合**:
```bash
terraform apply
```

**2. terraform.tfvarsファイルで上書きする場合**:
```hcl
# terraform.tfvars
aws_region = "us-east-1"
project_name = "my-ml-api"
task_memory = "2048"
```

**3. コマンドラインで上書きする場合**:
```bash
terraform apply -var="aws_region=us-west-2" -var="task_memory=2048"
```

---

### 3. `outputs.tf` - 出力値定義ファイル（24行）

**役割**: Terraform実行後に、デプロイされたリソースの情報を出力します。これらの情報は、後続の作業（APIテスト、Dockerイメージプッシュなど）で使用します。

#### 定義されている出力値

| 出力値名 | 説明 | 使用例 |
|---------|------|-------|
| `alb_dns_name` | ALBのDNS名 | APIエンドポイントのベースURL |
| `ecr_repository_url` | ECRリポジトリURL | Dockerイメージのプッシュ先 |
| `ecs_cluster_name` | ECSクラスター名 | AWS CLIでのクラスター操作 |
| `ecs_service_name` | ECSサービス名 | AWS CLIでのサービス操作 |
| `cloudwatch_log_group` | CloudWatchロググループ名 | ログの確認 |

#### 出力値の確認方法

```bash
# すべての出力値を表示
terraform output

# 特定の出力値を表示
terraform output alb_dns_name

# 出力値を環境変数に保存
export ALB_DNS=$(terraform output -raw alb_dns_name)
export ECR_REPO=$(terraform output -raw ecr_repository_url)

# 出力値を使用した例
curl http://$(terraform output -raw alb_dns_name)/health
```

---

### 4. `.terraform/` - プロバイダーキャッシュディレクトリ（自動生成）

**役割**: `terraform init`実行時に自動的に作成されるディレクトリです。AWSプロバイダーなどのプラグインがダウンロードされ、キャッシュされます。

**内容**:
- `providers/`: AWSプロバイダーのバイナリファイル
- その他のTerraform内部ファイル

**注意事項**:
- `.gitignore`に追加済み（Gitにコミットしない）
- 削除しても`terraform init`で再生成可能
- プロジェクト固有のキャッシュなので、共有不要

---

### 5. `.terraform.lock.hcl` - 依存関係ロックファイル（自動生成）

**役割**: Terraformが使用するプロバイダーのバージョンとチェックサムを記録し、チーム全体で同じバージョンを使用できるようにします。

**内容例**:
```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.31.0"
  constraints = "~> 5.0"
  hashes = [
    "h1:xyz123...",
    "zh:abc456...",
  ]
}
```

**重要性**:
- **Gitにコミットすべき**: チームメンバー間でプロバイダーバージョンを統一
- **自動更新される**: `terraform init -upgrade`実行時
- **セキュリティ**: チェックサムでプロバイダーの改ざんを検出

---

## 🔄 ファイル間の関係図

```
┌─────────────────────────────────────────────────────────┐
│                     terraform apply                       │
└───────────────────────────┬─────────────────────────────┘
                            │
              ┌─────────────┴─────────────┐
              │                           │
              ▼                           ▼
    ┌──────────────────┐        ┌──────────────────┐
    │  variables.tf    │───────>│    main.tf       │
    │ （変数定義）      │        │ （リソース定義）  │
    └──────────────────┘        └─────────┬────────┘
              ▲                           │
              │                           │
    ┌──────────────────┐                  │
    │terraform.tfvars  │                  │
    │（変数値上書き）   │                  │
    └──────────────────┘                  │
                                          ▼
                                ┌──────────────────┐
                                │  AWS Resources   │
                                │ (28個のリソース)  │
                                └─────────┬────────┘
                                          │
                                          ▼
                                ┌──────────────────┐
                                │   outputs.tf     │
                                │ （出力値定義）    │
                                └──────────────────┘
                                          │
                                          ▼
                                  terraform output
```

---

## 🛠 使用方法

### 基本的なワークフロー

```bash
# 1. 初期化（プロバイダーのダウンロード）
terraform init

# 2. 変数ファイルの作成（オプション）
cat > terraform.tfvars <<EOF
aws_region = "ap-northeast-1"
project_name = "ml-inference"
EOF

# 3. 実行計画の確認
terraform plan

# 4. リソースのデプロイ
terraform apply

# 5. 出力値の確認
terraform output

# 6. リソースの削除
terraform destroy
```

---

## 📊 作成されるAWSリソースの一覧

`terraform plan`を実行すると、以下の28個のリソースが作成されます：

### ネットワーク（7個）
- VPC × 1
- Internet Gateway × 1
- Subnet × 2
- Route Table × 1
- Route Table Association × 2

### セキュリティ（6個）
- Security Group × 2（ALB用、ECS用）
- Security Group Rule × 4（Ingress/Egress）

### コンピューティング（3個）
- ECS Cluster × 1
- ECS Task Definition × 1
- ECS Service × 1

### ロードバランシング（3個）
- Application Load Balancer × 1
- Target Group × 1
- Listener × 1

### コンテナレジストリ（2個）
- ECR Repository × 1
- ECR Lifecycle Policy × 1

### IAM（4個）
- IAM Role × 2（Task Execution Role、Task Role）
- IAM Role Policy × 1
- IAM Role Policy Attachment × 1

### Auto Scaling（2個）
- Application Auto Scaling Target × 1
- Application Auto Scaling Policy × 1

### 監視（1個）
- CloudWatch Log Group × 1

---

## 🔍 リソースの依存関係

Terraformは自動的に依存関係を解決しますが、主要な依存関係は以下の通りです：

```
VPC
 └─> Internet Gateway
 └─> Subnets
      └─> Route Table Association
      └─> Security Groups
           └─> ALB
                └─> Target Group
                     └─> Listener
                     └─> ECS Service
                          └─> ECS Task Definition
                               └─> ECR Repository
                               └─> IAM Roles
```

---

## 📝 カスタマイズ方法

### よくあるカスタマイズ例

#### 1. リージョンを変更
```hcl
# terraform.tfvars
aws_region = "us-west-2"
availability_zones = ["us-west-2a", "us-west-2b"]
```

#### 2. タスクのリソースを増強
```hcl
# terraform.tfvars
task_cpu = "512"      # 0.5 vCPU
task_memory = "2048"  # 2 GB
```

#### 3. Auto Scalingの範囲を拡大
```hcl
# terraform.tfvars
min_capacity = 2
max_capacity = 10
target_cpu_utilization = 60
```

#### 4. VPCのCIDRを変更
```hcl
# terraform.tfvars
vpc_cidr = "172.16.0.0/16"
public_subnet_cidrs = ["172.16.1.0/24", "172.16.2.0/24"]
```

---

## ⚠️ 注意事項

### 1. State管理
- 現在はローカルにstateファイルを保存（`terraform.tfstate`）
- **本番環境では**: S3バックエンド + DynamoDBロックを推奨

### 2. 機密情報
- `terraform.tfvars`に機密情報（パスワード、APIキーなど）を記載しない
- AWS認証情報は環境変数やAWS CLI設定を使用

### 3. リソース削除
- `terraform destroy`実行前に、以下を確認：
  - ECRリポジトリにイメージが残っていると削除失敗
  - 実行中のECSタスクは自動的に停止される

### 4. コスト
- Fargate、ALB、ECRには利用料金が発生
- 使用しない場合は`terraform destroy`で削除

---

## 🔗 関連ドキュメント

- **[SETUP_GUIDE.md](../docs/SETUP_GUIDE.md)** - セットアップ手順の詳細
- **[設計書.md](../docs/設計書.md)** - システム設計の詳細
- **[README.md](../README.md)** - プロジェクト全体の概要
- **[Terraform AWS Provider Documentation](https://registry.terraform.io/providers/hashicorp/aws/latest/docs)** - 公式ドキュメント

---

## 📚 参考: Terraformの基本コマンド

| コマンド | 説明 |
|---------|------|
| `terraform init` | プロバイダーのダウンロードと初期化 |
| `terraform fmt` | コードのフォーマット整形 |
| `terraform validate` | 構文チェック |
| `terraform plan` | 実行計画の確認（変更内容のプレビュー） |
| `terraform apply` | リソースのデプロイ |
| `terraform destroy` | リソースの削除 |
| `terraform output` | 出力値の表示 |
| `terraform show` | 現在のstateを表示 |
| `terraform state list` | 管理中のリソース一覧 |

---

このドキュメントにより、Terraformディレクトリ内の各ファイルの役割と内容を理解できます。実際の運用では、[SETUP_GUIDE.md](../docs/SETUP_GUIDE.md)を参照して、ステップバイステップでデプロイを進めてください。
