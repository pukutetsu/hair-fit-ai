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

### 検証済みと改善点

- Linuxの2 CPU相当で、公開テスト写真1枚と日本語の悩み1件から別々の画像を3枚生成。顔の保護範囲は画像ごとに画素一致を検査。
- `--bf16` は対応するCPUで速度を測るための引数です。通常は省略してください。計測値はPCやCPUで変わります。
- 日本語入力はキーワード照合で候補を選びます。対応語を読み取れない場合は一般候補を表示します。候補名と理由は生成を依頼した髪型を表し、画像には長さや形のずれがあり得ます。
- 検証写真が顔中心のため、肩に届く髪の再現精度が低い例がありました。スマホ実機、Windows環境、外出先からの利用は未検証です。
- モデルは [Stable Diffusion Inpainting](https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-inpainting) と [MediaPipe Image Segmenter](https://ai.google.dev/edge/mediapipe/solutions/vision/image_segmenter) です。
