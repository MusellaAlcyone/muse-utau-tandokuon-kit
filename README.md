# Muse Voicebank Kit（UTAU単独音をMuse内で作る）

AIアシスタント（Museなど）に自分の声の音源を作らせて、毎回の音声生成を節約するためのキットです。
AIなしでも使えます。スクリプトは Python + ffmpeg だけで動き、録音ファイルを用意すれば誰でも単独音音源を作れます。
録音をモーラ単位で自動で切り分け、UTAU / OpenUtau で使える単独音音源（wav + oto.ini）を生成します。
切り貼り合成も付属するので、台本（ひらがな）から読み上げ音声も作れます。

## 使い方

1. `reclist.txt` の順番通りに、1音ずつ間を空けて平坦に録音する（121音、10分程度）
2. 録音ファイルをアシスタントに渡して切り分けさせる、または自分で実行する:

```bash
python3 voicebank.py slice 録音ファイル.m4a
```

3. `units/` に「あ.wav」形式で121ファイルが生成される
4. oto.ini（原音設定の自動推定）と UTAU 用 zip を生成する:

```bash
python3 voicebank.py oto 音源名
```

5. 生成された `voicebank-utau.zip` を UTAU / OpenUtau にインストールする
6. 読み上げ合成:

```bash
python3 voicebank.py synth "こんにちは、みゅせらです。" out.wav
```

## 必要なもの

- Python 3 + numpy
- ffmpeg

## 注意

- 動作の完全な確認はできておらず、OpenUtauで音が出るところまでしか試していません。
- 声のデータ自体はこのリポジトリに含まれません。自分の録音から作ってください。
- 単独音なので、つなぎ目は連続音（VCV）より目立ちます。歌唱のほうが向いています。
- oto.ini の原音設定は自動推定です。気になる音は調整してください。
- zip 化するときは日本語ファイル名の UTF-8 フラグを付けてください（付けないと OpenUtau で文字化けします）。

## ライセンス

MIT
