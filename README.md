# hair-fit-ai
## スマホから試すローカル版

パソコンのCPUで髪型画像を作り、同じ信頼できるWi-Fiのスマホで表示する試作です。GitHub Pagesは静的ファイルを配信するため、Pythonの画像生成サーバーはパソコン上で起動します。スマホとPC間はHTTPです。インターネットへのポート開放や転送は不要です。画像と入力は生成処理に使い、アプリはディスクに保存しません。

### パソコンの初回設定

Python 3.12の仮想環境を用意し、リポジトリのルートで順に実行します。以下の `python` は仮想環境のものを使ってください。

```sh
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r local/requirements.txt
python local/download_models.py
python local/serve.py --model-dir local/models/inpainting --segmenter local/models/selfie-model.tflite
```

モデルのダウンロードには約2 GBとインターネット接続が必要です。取得後の生成処理はローカルで動きます。まずPCで `http://127.0.0.1:8765/` を開いて確認します。

スマホを接続するときは、上の最後のコマンドを停止し、末尾に `--host 192.168.1.23` のようにPCの実際のプライベートIPv4アドレスを加えて起動します。同じWi-Fiのスマホで、起動時に表示されるアドレスを開きます。WindowsのIPアドレスは `ipconfig` のWi-Fi欄の「IPv4 アドレス」で確認できます。検証後はPC側のコマンドを Ctrl+C で停止できます。

### 1ページで診断する

顔と髪全体が写った顔写真と、現在または参考にしたい髪型の写真を選びます。顔型、髪の太さ、毛量、クセ、希望する長さ、朝のセット時間に同じページで答えます。自由入力は任意です。「髪型を3案生成」を押すと、結果が同じページに順次表示されます。

顔写真を生成画像の元にし、髪型写真で検出した髪から色と、顔も写っている場合はおおよその長さを推定します。写真からの長さ推定は参考で、選択した仕上がりの長さを優先します。

### 検証済みと改善点

- Linuxの2 CPU相当で、公開テスト写真と日本語の入力で画像を3枚生成。顔の保護範囲は画像ごとに画素一致を検査。
- `--bf16` は対応するCPUで速度を測るための引数です。通常は省略してください。計測値はPCやCPUで変わります。
- 自由入力はキーワード照合で候補選びに反映します。対応語を読み取れない場合は選択回答と写真を使います。候補名と理由は生成を依頼した髪型を表し、画像には長さや形のずれがあり得ます。
- 検証写真が顔中心のため、肩に届く髪の再現精度が低い例がありました。スマホ実機、Windows環境、外出先からの利用は未検証です。
- モデルは [Stable Diffusion Inpainting](https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-inpainting) と [MediaPipe Image Segmenter](https://ai.google.dev/edge/mediapipe/solutions/vision/image_segmenter) です。

### 相談データの更新

`docs/catalog.json` に髪型、参照した公開資料、自分たちの言葉で整理した相談例を管理します。相談例の回答条件・キーワードが一致すると、対応する髪型の候補点が上がり、関連する相談の回答と資料リンクを表示します。資料を追加するときは地域とURLを記録し、公開記事を要約して登録してください。相談データの著者や利用者の写真は取り込みません。公開サイトでの回答からの提案はブラウザー内で完結し、写真を使う生成はローカルサーバーで動きます。

### 提案改善の評価を検証する

通常起動と公開サイトでは評価収集は無効です。架空データの検証時は、ローカル起動コマンドに `--feedback-db local/feedback-test.sqlite3` を加えます。写真生成を使わず「回答から髪型を3案見る」で提案を表示し、任意の評価を送れます。DBは公開ディレクトリに置けません。

- 評価1回の送信で、悩みの分類1件と候補3件について表示カウンタを加算し、「参考になった」に選んだ候補のカウンタを加算します。「参考になった候補はない」も選べます。表示カウンタの対象は評価に協力した回に限ります。
- 分類と候補は登録済みIDだけを受け付け、DBには分類、候補ID、件数のみ保存します。評価用のデータとして写真、自由入力の原文、利用者ID、日時を保存しません。
- 同じ分類と候補の評価協力が20件に達した場合に、同じ根拠点の候補同士の順序にだけ集計値を使います。評価は主観的な参考指標で、カット後の効果は測りません。
- ローカル試作では同じ結果画面からの送信を1回に制限します。ページの再読み込みなどをまたぐ重複投票を防ぐ仕組みはありません。
- 一般公開で収集を始める場合は、保存先と運営者の問い合わせ窓口を確定し、ホスティング側の接続ログ、保存期間、削除手順を確認したうえで、実態に合わせたプライバシー表示を公開します。

### 公開用の評価保存先

`deploy/` は Cloudflare Workers の静的ファイル配信と D1 を使う構成です。画像生成は従来のローカル版で行います。

1. Cloudflare の運営アカウントで `hair-fit-feedback` を作成し、選んだデータ保存条件と無料プランを管理画面で確認します。D1 の APAC は配置ヒントで、日本国内固定を意味しません。
2. `deploy/wrangler.example.jsonc` を `deploy/wrangler.jsonc` にコピーし、実際の D1 データベース ID を設定します。`npx wrangler d1 migrations apply FEEDBACK_DB --remote --config deploy/wrangler.jsonc` でテーブルを準備します。
3. 初回は `FEEDBACK_ENABLED=false` で公開候補を確認します。Cloudflareのダッシュボードで Workers Logs、呼び出しログ、トレース、Logpush・転送設定を確認します。アプリの設定でログを無効にしても、配信・セキュリティ上の事業者側ログの有無や保持期間は別です。
4. 公開用問い合わせ先と実際の保存先・ログ条件をプライバシー表示に記載し、テストデータと運用DBを分けた状態で、`PRIVACY_CONTACT` に公開用 `mailto:` または `https:` URLを設定します。運用開始時に `FEEDBACK_ENABLED=true` とし、`npx wrangler deploy --config deploy/wrangler.jsonc` で反映します。停止時は `false` に戻します。
5. 集計値に誤りがあった場合の更新・削除は D1 管理画面で行います。集計前の写真・自由入力・アクセスログは評価テーブルに入りません。個人単位の評価の照合や取り消しは、個人を識別する情報を持たない設計上できません。連続投稿を抑えるため、Cloudflareのレート制限で接続元IPを使い、評価用DBには保存しません。制限は1分あたり10件、Cloudflareの処理拠点単位です。別のWorkerで同じ名前空間IDを使わないよう確認してください。

公式資料：[D1 の保存場所](https://developers.cloudflare.com/d1/configuration/data-location/)・[D1 の料金](https://developers.cloudflare.com/d1/platform/pricing/)・[Workers Logs](https://developers.cloudflare.com/workers/observability/logs/workers-logs/)。

問い合わせ窓口を新規に作る場合は、運営用Googleアカウントで Apps Script を開き、`deploy/create-contact-form.gs` を貼り付けて `createHairFitContactForm` を実行します。実行ログの「編集画面」でタイトル・質問を確認し、［公開］から［リンクを知っているすべてのユーザー］を回答者に設定します。［回答］のメニューで新規回答のメール通知を設定します。回答結果の概要は非表示で、回答者には回答の閲覧権を付けません。サイトに掲載するのは回答者用のリンクです。
