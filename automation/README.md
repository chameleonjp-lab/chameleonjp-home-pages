# イレギュラーの自動公開

[作品](https://github.com/chameleonjp-lab/irregular)の `main` と、公開ブランチ `gh-pages` の `release/irregular.json` を GitHub Actions で照合します。5分間隔で実行を予約します。GitHub 側の混雑で遅れる場合は、Actions の「Publish merged Irregular updates」を main で実行できます。

1. 先頭のコミットがすでに配信設定に入っている場合は終了します。作品の main にマージされた PR のコミットと一致するときだけ更新に進みます。
2. Git の各ファイルの SHA-256 を計算します。サイト側の許可リスト、必須ファイル、共有先、GitHub アーカイブとの一致を検査します。作品のプログラムは実行しません。
3. 作品と公開ブランチが検査中に変わっていないことを確認し、公開ブランチの配信一覧だけを更新します。既存の Pages ワークフローに配信を依頼します。公開後の全ファイル照合は Pages 側で確認します。

公開先は [https://chameleonjp.com/irregular/](https://chameleonjp.com/irregular/) です。公開前の検査で失敗した場合は公開中の版を維持します。新しい種類の素材やファイル構成を追加した場合は、公開用の許可リストを確認してください。

## ローカル検査

`site/` に同リポジトリの gh-pages を用意し、`PYTHONPATH="$PWD/site/release" python3 -B automation/test_irregular_sync.py` を実行します。
