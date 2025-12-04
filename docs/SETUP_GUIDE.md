# セットアップガイド

このドキュメントでは、ML Inference API on ECS Fargateプロジェクトの初回セットアップ手順を説明します。
セットアップガイドでは、以下の内容を説明しています：

1. **前提条件**
   - 必要なツールのインストール（Terraform、Docker、AWS CLI）
   - AWS認証情報の設定

2. **インフラ構築**
   - Terraformの初期化と設定
   - 変数ファイルの作成
   - AWSリソースのデプロイ（VPC、ECS、ALB、ECRなど）

3. **Dockerイメージのビルドとデプロイ**
   - コンテナイメージのビルド
   - ECRへのプッシュ
   - ECSタスク定義の更新

4. **動作確認**
   - ヘルスチェックエンドポイントのテスト
   - 感情分析エンドポイントのテスト
   - CloudWatchログの確認

5. **Auto Scalingの検証**
   - 負荷テストツールのインストール
   - 負荷テストの実行
   - スケーリング動作の確認

6. **クリーンアップ**
   - ECRイメージの削除
   - Terraformによるリソース削除
   - 完全な環境の削除手順

7. **トラブルシューティング**
   - よくある問題と解決方法
   - ログの確認方法
   - デバッグ手順

### クイックスタート

すぐに試したい方向けの簡易手順：

```bash
# 1. リポジトリをクローン
git clone <repository-url>
cd <project-directory>

# 2. Terraformでインフラを構築
cd terraform
terraform init
terraform apply

# 3. 出力値を環境変数に保存
export ECR_REPO=$(terraform output -raw ecr_repository_url)
export ALB_DNS=$(terraform output -raw alb_dns_name)

# 4. Dockerイメージをビルド・プッシュ
cd ..
docker build -t ml-inference .
aws ecr get-login-password --region ap-northeast-1 | docker login --username AWS --password-stdin ${ECR_REPO}
docker tag ml-inference:latest ${ECR_REPO}:latest
docker push ${ECR_REPO}:latest

# 5. 動作確認
curl -s http://${ALB_DNS}/health | jq
```

---

## 📋 前提条件

以下のツールがインストールされていることを確認してください：

### 必須ツール

| ツール | バージョン | 確認コマンド | インストール方法 |
|--------|-----------|------------|----------------|
| **Terraform** | >= 1.0 | `terraform version` | [公式サイト](https://www.terraform.io/downloads) |
| **Docker** | >= 20.10 | `docker --version` | [公式サイト](https://docs.docker.com/get-docker/) |
| **AWS CLI** | >= 2.0 | `aws --version` | [公式サイト](https://aws.amazon.com/cli/) |

### オプションツール

| ツール | 用途 | 確認コマンド |
|--------|------|------------|
| **jq** | JSONレスポンスの整形 | `jq --version` |
| **hey** | 負荷テスト | `hey -version` |

### AWS認証情報の設定

AWS CLIが認証情報を使用できるように設定します：

```bash
# 認証情報の設定（まだ設定していない場合）
aws configure

# 入力が求められる項目:
# - AWS Access Key ID
# - AWS Secret Access Key
# - Default region name: ap-northeast-1
# - Default output format: json

# 認証情報の確認
aws sts get-caller-identity
```

出力例：
```json
{
    "UserId": "AIDACKCEVSQ6C2EXAMPLE",
    "Account": "123456789012",
    "Arn": "arn:aws:iam::123456789012:user/your-username"
}
```

---

## 🚀 セットアップ手順

### ステップ1: リポジトリのクローン

```bash
# リポジトリをクローン
git clone <repository-url>
cd <project-directory>

# ディレクトリ構造を確認
ls -la
```

---

### ステップ2: Terraformによるインフラ構築

#### 2-1. Terraform初期化

```bash
cd terraform

# Terraformを初期化（プロバイダーのダウンロード）
terraform init
```

出力例：
```
Initializing the backend...
Initializing provider plugins...
- Finding hashicorp/aws versions matching "~> 5.0"...
- Installing hashicorp/aws v5.x.x...

Terraform has been successfully initialized!
```

#### 2-2. 変数ファイルの作成（オプション）

すべての変数には`variables.tf`でデフォルト値が設定されているため、`terraform.tfvars`ファイルの作成は**オプション**です。デフォルト設定をそのまま使用する場合は、このステップをスキップして「2-3. 実行計画の確認」に進むことができます。

**デフォルト設定をカスタマイズしたい場合**は、`terraform.tfvars`ファイルを作成します：

```bash
cat > terraform.tfvars <<EOF
# AWS設定
aws_region = "ap-northeast-1"

# プロジェクト名（リソース名のプレフィックスとして使用）
project_name = "ml-inference"

# VPC CIDR
vpc_cidr = "10.0.0.0/16"

# パブリックサブネットのCIDR（2つのAZ）
public_subnet_cidrs = ["10.0.1.0/24", "10.0.2.0/24"]

# アベイラビリティゾーン
availability_zones = ["ap-northeast-1a", "ap-northeast-1c"]

# ECSタスク設定
task_cpu    = "256"   # 0.25 vCPU
task_memory = "1024"  # 1 GB

# コンテナポート
container_port = 8080

# Auto Scaling設定
desired_count           = 1   # 初期タスク数
min_capacity           = 1   # 最小タスク数
max_capacity           = 3   # 最大タスク数
target_cpu_utilization = 70  # 目標CPU使用率（%）

# コンテナイメージ（初回は空文字列で可）
container_image = ""
EOF
```

**注意**: `container_image`は初回デプロイ時は空文字列で構いません。空の場合、Terraformは自動的にECRリポジトリURLに`latest`タグを付加したイメージを使用します。

#### 2-3. 実行計画の確認

```bash
# 実行計画を生成・確認
terraform plan
```

以下のリソースが作成されることを確認します：
- VPC（1個）
- Subnets（2個）
- Internet Gateway（1個）
- Route Table（1個）
- Security Groups（2個：ALB用、ECS用）
- ECR Repository（1個）
- ECS Cluster（1個）
- ECS Task Definition（1個）
- ECS Service（1個）
- Application Load Balancer（1個）
- Target Group（1個）
- IAM Roles（2個：Task Execution Role、Task Role）
- CloudWatch Log Group（1個）
- Auto Scaling設定（2個）

**合計**: 約28個のリソースが作成されます。

#### 2-4. インフラのデプロイ

```bash
# インフラをデプロイ
terraform apply

# 確認プロンプトが表示されるので、内容を確認して "yes" を入力
```

デプロイには約5-10分かかります。完了すると、以下のような出力が表示されます：

```
Apply complete! Resources: 28 added, 0 changed, 0 destroyed.

Outputs:

alb_dns_name = "ml-inference-alb-1234567890.ap-northeast-1.elb.amazonaws.com"
cloudwatch_log_group = "/ecs/ml-inference-api"
ecr_repository_url = "123456789012.dkr.ecr.ap-northeast-1.amazonaws.com/ml-inference"
ecs_cluster_name = "ml-inference-cluster"
ecs_service_name = "ml-inference-service"
```

**重要**: 初回デプロイ時は、ECRにDockerイメージがまだ存在しないため、ECSタスクは起動に失敗します。これは正常な動作です。ステップ3でDockerイメージをプッシュした後、ステップ4でECSサービスを更新することで、タスクが正常に起動します。

#### 2-5. 出力値の保存

後の手順で使用するため、出力値を環境変数に保存します（terraformディレクトリ内で実行）：

```bash
# 環境変数に出力値を保存
export ALB_DNS=$(terraform output -raw alb_dns_name)
export ECR_REPO=$(terraform output -raw ecr_repository_url)
export AWS_REGION="ap-northeast-1"

# 確認
echo "ALB DNS: ${ALB_DNS}"
echo "ECR Repository: ${ECR_REPO}"
echo "AWS Region: ${AWS_REGION}"
```

**注意**: これらの環境変数は、以降のステップでも引き続き使用します。

---

### ステップ3: Dockerイメージのビルドとプッシュ

#### 3-1. プロジェクトルートに戻る

```bash
# terraformディレクトリからプロジェクトルートに戻る
cd ..
```

#### 3-2. Dockerイメージのビルド

```bash
# Dockerイメージをビルド
docker build -t ml-inference:latest .

# ビルド成功を確認
docker images | grep ml-inference
```

出力例：
```
ml-inference   latest   a1b2c3d4e5f6   1 minute ago   1.2GB
```

#### 3-3. ECRへのログイン

```bash
# ECRにログイン
aws ecr get-login-password --region ${AWS_REGION} | \
  docker login --username AWS --password-stdin ${ECR_REPO}
```

成功すると以下のメッセージが表示されます：
```
Login Succeeded
```

#### 3-4. イメージのタグ付けとプッシュ

```bash
# イメージにECRタグを付与
docker tag ml-inference:latest ${ECR_REPO}:latest

# ECRにプッシュ
docker push ${ECR_REPO}:latest
```

プッシュには数分かかります。完了すると以下のような出力が表示されます：

```
latest: digest: sha256:abc123... size: 2345
```

#### 3-5. ECRイメージの確認

```bash
# ECRリポジトリのイメージを確認
aws ecr describe-images \
  --repository-name ml-inference \
  --region ${AWS_REGION}
```

---

### ステップ4: ECSサービスの更新

Dockerイメージをプッシュした後、ECSサービスを更新して新しいイメージでタスクを起動します：

```bash
# ECSサービスを強制的に新しいデプロイメントで更新
aws ecs update-service \
  --cluster ml-inference-cluster \
  --service ml-inference-service \
  --force-new-deployment \
  --region ${AWS_REGION}
```

または、Terraformを使用してサービスを更新する場合：

```bash
cd terraform

# terraform.tfvarsが存在する場合、container_imageを明示的に設定
# （手動でterraform.tfvarsを編集）
# container_image = "<ECR_REPO_URL>:latest"

# 変更を適用
terraform apply

cd ..
```

---

### ステップ5: デプロイの検証

#### 5-1. ECSタスクの起動確認

```bash
# ECSサービスの状態を確認
aws ecs describe-services \
  --cluster ml-inference-cluster \
  --services ml-inference-service \
  --region ${AWS_REGION} \
  --query 'services[0].{Status:status,Running:runningCount,Desired:desiredCount}'
```

出力例：
```json
{
    "Status": "ACTIVE",
    "Running": 1,
    "Desired": 1
}
```

**注意**: モデルのダウンロードと読み込みに約2-3分かかります。`Running`が`Desired`と一致するまで待ちます。

#### 5-2. CloudWatchログの確認

```bash
# 最新のログを確認
aws logs tail /ecs/ml-inference-api \
  --region ${AWS_REGION} \
  --follow
```

以下のようなログが表示されれば、起動成功です：

```
2025-12-04 10:30:00 - main - INFO - Model loaded successfully
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8080
```

Ctrl+C でログ監視を終了します。

#### 5-3. ヘルスチェックエンドポイントのテスト

```bash
# ヘルスチェックエンドポイントをテスト
curl -s http://${ALB_DNS}/health | jq
```

期待される出力：
```json
{
  "status": "healthy",
  "model_loaded": true,
  "timestamp": "2025-12-04T01:37:45.324646Z"
}
```

#### 5-4. 感情分析エンドポイントのテスト

**ポジティブテスト**：

```bash
curl -s -X POST http://${ALB_DNS}/predict \
  -H "Content-Type: application/json" \
  -d '{"text": "This product is amazing! I love it!"}' | jq
```

期待される出力：
```json
{
  "label": "POSITIVE",
  "score": 0.999887228012085,
  "processing_time_ms": 1414.98
}
```

**ネガティブテスト**：

```bash
curl -s -X POST http://${ALB_DNS}/predict \
  -H "Content-Type: application/json" \
  -d '{"text": "This is terrible. I hate it."}' | jq
```

期待される出力：
```json
{
  "label": "NEGATIVE",
  "score": 0.9996533393859863,
  "processing_time_ms": 133.78
}
```

---

### ステップ6: Auto Scalingの検証（オプション）

Auto Scaling機能をテストする場合は、負荷テストツールを使用します。

#### 6-1. 負荷テストツールのインストール（hey）

**Linux**:
```bash
wget https://hey-release.s3.us-east-2.amazonaws.com/hey_linux_amd64
chmod +x hey_linux_amd64
sudo mv hey_linux_amd64 /usr/local/bin/hey
```

**macOS**:
```bash
brew install hey
```

#### 6-2. テストペイロードの作成

```bash
cat > payload.json <<EOF
{"text": "This is a test message for load testing purposes."}
EOF
```

#### 6-3. 負荷テストの実行

```bash
# 3分間、並列度50で負荷をかける
hey -z 3m -c 50 -m POST \
  -H "Content-Type: application/json" \
  -D payload.json \
  http://${ALB_DNS}/predict
```

#### 6-4. Auto Scalingの確認

別のターミナルで、タスク数の変化を監視します：

```bash
# タスク数を定期的に確認（30秒ごと）
watch -n 30 'aws ecs describe-services \
  --cluster ml-inference-cluster \
  --services ml-inference-service \
  --region ${AWS_REGION} \
  --query "services[0].runningCount"'
```

期待される動作：
1. 初期状態: 1タスク
2. CPU使用率が70%を超える: 2タスクにスケールアウト（約60-90秒後）
3. CPU使用率が30%未満に低下: 1タスクにスケールイン（約180秒後）

#### 6-5. Auto Scalingアクティビティの確認

```bash
# スケーリングアクティビティを確認
aws application-autoscaling describe-scaling-activities \
  --service-namespace ecs \
  --resource-id service/ml-inference-cluster/ml-inference-service \
  --region ${AWS_REGION} \
  --max-results 5
```

出力例：
```json
{
    "ActivityId": "...",
    "Description": "Setting desired count to 2",
    "Cause": "monitor alarm TargetTracking-service/ml-inference-cluster/ml-inference-service-AlarmHigh triggered policy ml-inference-cpu-autoscaling",
    "StatusCode": "Successful"
}
```

---

## 🧹 クリーンアップ

使用後は、リソースを削除してAWS利用料金を削減します。

### ステップ1: ECRイメージの削除

```bash
# ECRリポジトリのイメージを削除
aws ecr batch-delete-image \
  --repository-name ml-inference \
  --region ${AWS_REGION} \
  --image-ids imageTag=latest
```

### ステップ2: Terraformでインフラを削除

```bash
cd terraform

# インフラを削除
terraform destroy

# 確認プロンプトが表示されるので、"yes" を入力
```

削除には約5分かかります。

### ステップ3: ECRリポジトリの強制削除（必要な場合）

イメージが残っていてECRリポジトリが削除できない場合：

```bash
# イメージごとリポジトリを強制削除
aws ecr delete-repository \
  --repository-name ml-inference \
  --region ${AWS_REGION} \
  --force
```

### ステップ4: クリーンアップの確認

```bash
# VPCが削除されたことを確認
aws ec2 describe-vpcs \
  --filters "Name=tag:Name,Values=ml-inference-vpc" \
  --region ${AWS_REGION}

# ECSクラスターが削除されたことを確認
aws ecs list-clusters \
  --region ${AWS_REGION}

# ECRリポジトリが削除されたことを確認
aws ecr describe-repositories \
  --region ${AWS_REGION}
```

すべてのコマンドで空の結果が返れば、クリーンアップ完了です。

---

## 🔧 トラブルシューティング

### タスクが起動しない

**症状**: ECSタスクが`PENDING`状態のまま、または繰り返し再起動する

**原因と対処**:

1. **メモリ不足**: CloudWatchログで`OutOfMemoryError`を確認
   - 対処: `terraform/variables.tf`の`task_memory`を増加（例: 2048）

2. **ヘルスチェック失敗**: ALB Target Groupでタスクが`unhealthy`
   - 対処: `terraform/main.tf`の`health_check_grace_period_seconds`を延長（例: 300）

3. **ECRイメージがない**: タスク定義で指定したイメージがECRに存在しない
   - 対処: ステップ3を再実行してイメージをプッシュ

### ALBエンドポイントが応答しない

**症状**: `curl`コマンドがタイムアウトする

**原因と対処**:

1. **タスクが起動していない**: ECSサービスの状態を確認
   ```bash
   aws ecs describe-services --cluster ml-inference-cluster --services ml-inference-service --region ${AWS_REGION}
   ```

2. **Security Groupの設定ミス**: ALBのSecurity Groupでポート80が開いているか確認
   ```bash
   aws ec2 describe-security-groups --filters "Name=tag:Name,Values=ml-inference-alb-sg" --region ${AWS_REGION}
   ```

3. **DNS伝播待ち**: ALB作成直後はDNSが浸透していない可能性
   - 対処: 5-10分待ってから再試行

### Auto Scalingが動作しない

**症状**: 負荷をかけてもタスク数が増えない

**原因と対処**:

1. **CPU使用率が閾値に達していない**: CloudWatchメトリクスを確認
   ```bash
   aws cloudwatch get-metric-statistics \
     --namespace AWS/ECS \
     --metric-name CPUUtilization \
     --dimensions Name=ServiceName,Value=ml-inference-service Name=ClusterName,Value=ml-inference-cluster \
     --start-time $(date -u -d '10 minutes ago' +%Y-%m-%dT%H:%M:%S) \
     --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
     --period 60 \
     --statistics Average \
     --region ${AWS_REGION}
   ```

2. **Cooldown期間中**: スケーリング直後は一定時間スケーリングが抑制される
   - 対処: Scale-out cooldown（60秒）、Scale-in cooldown（180秒）を待つ

3. **最大タスク数に達している**: 既に3タスク起動している
   - 対処: `terraform/variables.tf`の`max_capacity`を増加

---

## 📚 参考情報

### コスト見積もり

このPoCを1時間実行した場合の概算コスト（ap-northeast-1リージョン）：

| サービス | 使用量 | 時間単価 | 備考 |
|---------|--------|---------|------|
| ECS Fargate | 0.25 vCPU, 1 GB | 約 $0.05 | 1タスク稼働時 |
| ALB | 1時間 | 約 $0.03 | 固定費 + データ転送費 |
| ECR | 1 GBストレージ | 約 $0.0001 | 月額$0.10 |
| CloudWatch Logs | 1 GB | 約 $0.0005 | 取り込み料金 |
| **合計** | - | **約 $0.08/時** | データ転送費別途 |

**注意**: Auto Scalingでタスク数が増えると、コストも比例して増加します。

### デフォルト設定値

| 項目 | デフォルト値 | 説明 |
|------|------------|------|
| AWS Region | ap-northeast-1 | 東京リージョン |
| Task CPU | 256 units | 0.25 vCPU |
| Task Memory | 1024 MB | 1 GB |
| 最小タスク数 | 1 | Auto Scalingの下限 |
| 最大タスク数 | 3 | Auto Scalingの上限 |
| CPU目標値 | 70% | スケールアウトトリガー |
| コンテナポート | 8080 | FastAPI待ち受けポート |

---
