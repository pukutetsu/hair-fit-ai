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
