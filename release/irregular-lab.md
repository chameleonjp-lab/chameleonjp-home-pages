# イレギュラーを実験場に掲載するまで

[ゲーム](https://chameleonjp.com/irregular/) ・ [実験場](https://chameleonjp.com/chameleonjp_lab/) ・ [作品一覧](https://chameleonjp.com/chameleonjp_lab/games.html)

## 背景

ゲームは公開済みで、ゲームから実験場へのリンクだけがあった。[うさぎの星拾いの掲載](https://github.com/chameleonjp-lab/chameleonjp-home-pages/pull/80) と同じく、実験場からも作品を開けるようにする。表示する統計はプレー回数の1項目。ランキング、人数、ゲーム内の成績は対象に含めない。

| 担当 | 内容 |
| --- | --- |
| [実験場 #311](https://github.com/chameleonjp-lab/chameleonjp_lab/pull/311) | 共通の送信処理で開始IDをまとめて渡す。統計を作る際、プレー回数だけを出力する |
| [ゲーム #15](https://github.com/chameleonjp-lab/irregular/pull/15) | 言語を引き継ぎ、手動でプレーが始まった時にだけ開始を記録する。[操作別の計上条件](https://github.com/chameleonjp-lab/irregular/blob/d7117efec719ecb63ba54b73984c491f36cf932b/docs/lab.md) |
| [掲載処理](irregular_lab.py) | 15言語の題名と紹介文、既存の共有画像、アクション欄、検索、作品詳細、シェア、作品一覧を追加する |
| [公開集計の検査](review_candidate.py) | 初回は累計0で月別の行がない状態を許容する。以後は作品の消失、累計減少、参加者数の混入を拒否する |

ゲームの公開版、実験場の送信用スクリプト、一覧、ガイドを同じ配信物にまとめた。既存の実験場ページは公開済みの原本から復元して検証するため、今回の追加分も元に戻せる形で重ねる。次の配信でも、復元した一覧とガイドが従来の検査を通ることを要求する。

## 確認したこと

- 実験場の既存の集計方式を利用し、公式の[集計ファイル生成](https://github.com/chameleonjp-lab/chameleonjp_lab/actions/runs/51277098517)で作品名、正規URL、累計0を確認。テスト用の開始は残していない。
- Chromiumで公開手順から再構成したディレクトリを開き、一覧に1件だけ載ること、アクション分類、作品画像、イレギュラー・いれぎゅらー・IRREGULARでの検索、15言語の題名・説明・起動URLを確認した。
- 詳細画面で2作品に異なる回数を返す模擬APIを使った。一覧閲覧だけでは個別取得せず、各作品を開くとその回数だけを表示し、同じ作品を1分以内に開き直す際は再取得しなかった。実際の端末からの試験送信は行っていない。
- 公開対象はゲーム191ファイル。マージされた版から作成した [配信ファイル一覧](irregular.json) と手元の検査版が一致した。実験場の共通送信処理は #311 の内容と一致した。

## 再検証

リポジトリのルートで次を実行する。

```sh
python3 release/test_catalog.py
python3 release/test_refresh_counts.py
python3 release/test_counts_browser_origin.py
python3 release/test_spinner_schedule.py
```

公開後は GitHub Pages のログでゲーム本体のコミット、公開版のカード・ガイド・送り先、プレー回数の取得、配信した集計ファイルの照合結果を確認する。集計画面と一覧の更新には時間差がある。
