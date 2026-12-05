# Linux VMにコンテナーなしで配置する

Oracle Cloud等のLinux VMで、Pythonの仮想環境と既存のCaddy構成を使います。必要なものはPython 3.12、venv、OpenMPランタイム、Caddy 2、VMを指すDNS名です。クラウド契約、DNS、証明書の発行は実際のVMで設定します。

1. 専用ユーザーとグループ `hair-fit` を作成します。クラウド用ブランチを `/opt/hair-fit` に配置します。サービスからコードは読み取り、`/opt/hair-fit/local/models` は書き込みできるようにします。
2. `/opt/hair-fit/.venv` を Python 3.12 で作り、CPU版PyTorch 2.8.0を公式のCPU wheel indexからインストールします。続けて同じ環境に `local/requirements.txt` をインストールします。
3. `/etc/hair-fit/generator.env` に `HAIR_PUBLIC_ORIGIN=https://<実際のドメイン>` を設定します。`deploy/oci/hair-fit.service` をsystemdに登録して起動します。初回起動ではモデルを取得します。
4. Caddyに `deploy/oci/Caddyfile` を設定します。Caddyサービスの環境ファイルに `HAIR_DOMAIN` と `HAIR_PASSWORD_HASH` を指定します。Caddyの `hash-password` で生成したハッシュを使います。ホストではTCP 80・443を開き、8765はループバックに置きます。
5. HTTPSで開き、認証のないリクエストが拒否されることを確認します。ログイン後、許諾済みの検証写真を使って3案生成と保存まで確認します。写真や回答がファイル・ログにないことを確認し、接続情報の扱いはホスト側の設定も確認します。

検証環境のベースモデルを使った起動確認は、モデル取得済みの状態で実施しています。無料VM実機の起動速度、ARMでの依存関係、DNS、証明書、Caddyを経由したスマホでの生成は配置先が決まってから確認します。

検証環境のx86-64 LinuxでCPUのfloat32モードを起動し、許諾済み写真を使って異なる3枚のPNGを生成しました。生成リクエストの所要時間は約259秒、プロセスのピーク常駐メモリは約5.2 GiBでした。systemdへの登録を伴う起動確認は実際のVMで行います。
