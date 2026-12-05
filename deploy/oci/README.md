# クラウド画像生成の試用構成

Web画面と3案生成APIを同じHTTPSアドレスで動かします。既存の本人写真ベースの生成モデルをCPUで実行します。画像生成に有料AI APIは使いません。

## 配置条件

- Oracle Cloud Always Free対象のLinux VM、Arm64またはx86-64。Ampere A1の新規無料枠では2 OCPU・12 GBが現在の上限です。契約・リージョンの空きや性能は実機で確認します。
- DockerとDocker Compose v2、VMを指すDNS名、HTTPS証明書の発行に必要なTCP 80・443。アプリ本体の8765番はループバック専用です。
- ブラウザー認証用パスワード。Caddyの `hash-password` で作成し、平文をファイルや履歴に残しません。

`deploy/oci/.env` に次の2行を用意します。ハッシュはシングルクォートで囲みます。

```dotenv
HAIR_DOMAIN=your-host.example.org
HAIR_PASSWORD_HASH='<Caddy の bcrypt ハッシュ>'
```

リポジトリのルートで `docker compose -f deploy/oci/compose.yaml up -d --build` を実行します。初回はベースモデルのダウンロードと初期化が必要です。ブラウザー認証のユーザー名は `hair` です。

コンテナーのビルドや保管に使う領域を確保できないVMでは、[Pythonとsystemdによる配置手順](native-linux.md)も使えます。

## ビルド検証

社内プロキシ等のCAが必要なビルドでは、ホストが信頼するCAバンドルを `docker build --secret id=build_ca,src=/etc/ssl/certs/ca-certificates.crt -f deploy/oci/Dockerfile .` のように渡せます。これはビルド時だけ参照します。検証環境では依存関係の取得を確認しましたが、コンテナー用ディスク不足でビルド完了に至りませんでした。実際に配置するVMでビルドと3案生成を確認してください。

## 無料運用の生成上限

初期値はサイト全体で日本時間の1日10回です。1回で3案を生成します。システム起動時に `HAIR_DAILY_LIMIT` で調整できます。保存するのは最新の日付と受付件数で、写真、回答、利用者IDは記録しません。上限に達すると翌日まで受付を止めます。これはアプリ側の上限なので、ホスティング事業者の使用量・課金設定は配置時に別途確認します。

## 公開確認

まず許諾済みの検証写真で、スマホから入力、同意、3案生成、PNG保存までを確認します。生成時には画面と同じホストに写真と回答を送信します。アプリは写真や回答をファイル・リクエストログに保存せず、既存の改善データ収集は無効です。ホストの接続情報の扱いは契約と実機の設定を確認します。

アプリはHTTPS用のオリジンが合う場合だけ生成リクエストを受け付けます。認証とTLSを担当するCaddy経由で使う構成です。サーバーの写真を学習用に流用する機能はありません。

- [Oracle Always Freeの仕様](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)
- [Oracle Free Tierの登録条件](https://www.oracle.com/cloud/free/faq/)

## カード登録なしの試用候補

Lightning AI Studioは公式案内上、カード登録なしで始められます。無料の標準CPU構成は4 CPU・16 GBで、無料アクティブCPUセッションには4時間の制限があります。Port viewerとAPI builderはWebアプリを接続する仕組みですが、このアプリで無料枠の利用可否、自動復帰、3案生成の応答時間、写真の保存・接続ログ、利用者を制限できるかは実機で確認します。写真送信の試験には許諾済みの検証写真を使います。

- [Lightning AI Studioの登録とCPU](https://platform.lightning.ai/studio)
- [無料枠とセッション上限](https://lightning.ai/pricing)
- [Webアプリを接続する手順](https://lightning.ai/docs/platform/build/host-web-apps/expose-web-apps)
