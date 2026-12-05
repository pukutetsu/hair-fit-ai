# 髪型画像モデルの追加学習試験

HairCSの `render/v4.zip` と `label/v4.csv` を使い、既存のインペイントモデルのUNetにLoRAを追加します。合成された髪型レンダー650枚とラベルのファイル名を照合しました。写真の投稿機能から集まる画像は使っていません。HairCSは非商用限定のため、この試験を非商用として扱い、画像・学習済み重みはリポジトリに収録していません。

- 提供元 [HairCS2027/HairCS](https://huggingface.co/datasets/HairCS2027/HairCS)
- リビジョン `a3106aa0355026e1eefeb05b3755c127f9514408`
- ライセンス [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)
- 取得したレンダーZIPのSHA-256 `a0cca43ed4c89bbf7b3fbf5ba58f70f09162fc7d2346bf949bc1ff2449de8a6e`
- 対応ラベルCSVのSHA-256 `d10a68773aa36034c930d70e920d482ba106ee713ff135d7f17eb20a893c187a`

既存の推論環境に `peft==0.18.0` を追加し、ファイル名を短くそろえて下のように実行します。

```text
python training/train-pilot.py --source ./haircs-v4 --model ./local/models/inpainting --output ./pilot-adapter --train-per-class 20 --holdout-per-class 8
```

128pxに切り出した正面レンダーのうち4分類・80枚で80ステップのCPU試験を実行し、重複のない32枚でノイズ予測誤差を照合しました。誤差は0.20959から0.14195に低下しました。この指標は合成画像での検証です。実写の本人らしさや髪型品質を比較する評価は継続中です。試験用の重みは公開版に反映していません。
