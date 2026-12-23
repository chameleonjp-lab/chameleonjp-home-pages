# イレギュラーの自動公開

[作品](https://github.com/chameleonjp-lab/irregular)の `main` と、公開ブランチ `gh-pages` の `release/irregular.json` を GitHub Actions で照合します。5分間隔で実行を予約します。GitHub 側の混雑で遅れる場合は、Actions の「Publish merged Irregular updates」を main で実行できます。

1. 先頭のコミットがすでに配信設定に入っている場合は終了します。作品の main にマージされた PR のコミットと一致するときだけ更新に進みます。
2. Git の各ファイルの SHA-256 を計算します。サイト側の許可リスト、必須ファイル、共有先、GitHub アーカイブとの一致を検査します。作品のプログラムは実行しません。
3. 作品と公開ブランチが検査中に変わっていないことを確認し、公開ブランチの配信一覧だけを更新します。既存の Pages ワークフローに配信を依頼します。公開後の全ファイル照合は Pages 側で確認します。

公開先は [https://chameleonjp.com/irregular/](https://chameleonjp.com/irregular/) です。公開前の検査で失敗した場合は公開中の版を維持します。新しい種類の素材やファイル構成を追加した場合は、公開用の許可リストを確認してください。

## ローカル検査

`site/` に同リポジトリの gh-pages を用意し、`PYTHONPATH="$PWD/site/release" python3 -B automation/test_irregular_sync.py` を実行します。

## #19 の公開遅延と再発防止

[ゲームの #19](https://github.com/chameleonjp-lab/irregular/pull/19) を取り込んだ後、予約時刻を過ぎても定期実行が始まらず、[手動実行](https://github.com/chameleonjp-lab/chameleonjp-home-pages/actions/runs/51434098361) では判定後の再照合が GitHub API の利用上限（403）で止まった。最初の照会だけが認証済みだった。

- 起動時、展開の前後、公開ブランチの更新直前の照合でジョブの GitHub トークンを使用。リダイレクトを追わず、トークンがなければ停止する。
- 読み取り時の一時的な接続障害、利用上限、HTTP 408・429・一部の 5xx に限り、3秒・9秒・27秒の間隔で最大3回再試行する。GitHub の指定待機時間を優先し、60秒を超える待機が必要ならエラーにする。権限不足、マージ不一致、ファイル検査失敗は再試行しない。push や Pages の起動を無条件に繰り返さない。
- 公開先のコミットを固定し、そのコミットに対する Pages 実行と本番照合ジョブの成功を確認する。検査失敗時は GitHub Actions に日本語のエラーと実行リンクを表示する。メールやアプリへの配信は GitHub の Actions 通知設定に従う。
- ゲーム側から起動する場合も、このリポジトリの main にある irregular.yml を workflow_dispatch で指定する。申告されたコミットは使用せず、ゲームの main とマージ済み PR を毎回 GitHub で確認する。定期実行と手動起動は同時に公開しない。

配信一覧の更新後に Pages が停止した場合は、公開ブランチの内容と失敗した実行履歴を確認する。配信一覧の一致だけでは本番の成功を判定できない。公開対象が変わっている場合は古い実行をやり直さない。

### ローカルでの再現

```sh
PYTHONPATH="$PWD/site/release" python3 -B -m unittest discover -s automation -p 'test_irregular*.py'
```

API 応答を置き換え、認証、失敗時の待機、別コミットの除外、検証のスキップ、配信一覧の差し戻しを検査する。外部への更新は行わない。

## 公開ブランチが同時に更新された場合

イレギュラー #20 の配信一覧を作成した直後、ホームの #90 が gh-pages に入った。[先に始まった Pages](https://github.com/chameleonjp-lab/chameleonjp-home-pages/actions/runs/51439044123) は古いアップロードを抑止したため、実行全体が成功でも本番照合はスキップされた。

本番照合が省略された場合は、gh-pages の先端が移動し、元と新しいコミットの release/irregular.json が同一の Git blob である場合に限り、新しいコミットの Pages を待つ。push と workflow_dispatch の両方が対象。PR のテスト、配信内容の相違、後続の公開失敗、本番検査のない成功で代用しない。監視側から追加の公開依頼は送らない。
