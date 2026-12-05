# Lightning AI Studioで無料生成を試す

無料のCPU Studioで動かすための配置用ファイルです。HTTPSはLightningのアプリ入口で終端し、同じホストの画面とAPIを接続します。新規契約、GPUへの切り替え、課金設定はこの手順に含みません。

1. [Lightning AI Studio](https://platform.lightning.ai/studio) で運営用アカウントと無料CPU Studioを作成し、`cloud-generation-pilot` ブランチを取得します。
2. Python 3.12の仮想環境 `.venv` とCaddy 2を用意します。CPU版PyTorch 2.8.0と `local/requirements.txt` を仮想環境に入れます。
3. API builderでポート8080を指定し、外向けHTTPS URLを確認します。Studio内のシークレットに `HAIR_PUBLIC_HOST` と、Caddyで生成した `HAIR_PASSWORD_HASH` を設定します。起動コマンドはプロジェクトルートで `sh deploy/lightning/run.sh` です。外から接続するユーザー名は `hair` です。
4. まず許諾済みテスト写真で、認証、アップロード前の同意、3案の生成と保存、Studioの休止後の復帰を確認します。ブラウザーに表示するURLと、プロキシを通過したリクエストのOriginが一致していることを確認します。

既定の生成受付は日本時間で1日10回です。リクエストの個人情報はアプリのログやファイルに保存しません。Lightning側の接続ログや無料枠、写真の扱いは実機確認が必要です。

- [無料Studioの仕様](https://lightning.ai/pricing)
- [アプリを公開ポートに接続する公式手順](https://lightning.ai/docs/platform/build/ai-studio/deploy-on-public-ports)
