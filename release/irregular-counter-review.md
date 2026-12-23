# 実験場の定期更新の検査

## 経緯と課題一覧

実験場とイレギュラーを、うさぎの星拾いの公開版と比較した。

| 番号 | 課題 | 対応 |
| --- | --- | --- |
| 1～3 | [実験場 #311](https://github.com/chameleonjp-lab/chameleonjp_lab/pull/311) 取り込み後に作品一覧の検査が停止。固定一覧だけでは再現できず、旧サイトからのリンクと画像も要修正 | [実験場 #312](https://github.com/chameleonjp-lab/chameleonjp_lab/pull/312) で修正し、[公開検査と配信](https://github.com/chameleonjp-lab/chameleonjp_lab/actions/runs/51281259442) が成功 |
| 4 | 回数の取得失敗時に、作品を開くたびに通信する | [公開側 #87](https://github.com/chameleonjp-lab/chameleonjp-home-pages/pull/87) で失敗時にも1分間の再取得制限を適用。未確認と実測0件を区別 |
| 5 | 定期実行側でイレギュラーの集計の異常を見逃す | [公開直前の検査](https://github.com/chameleonjp-lab/chameleonjp-home-pages/blob/d1aab1ea393e0355fcf28a52dad9c70422872e92/release/review_candidate.py) と同じ判定を定期実行にも適用 |
| 6 | #87のテスト環境修正で、定期実行側が照合する配信手順のファイル識別子が旧版のまま | 変更がオフラインでNodeの実行場所を渡す2行だけであることを確認。配信手順の照合値を新しい版に合わせ、補助プログラムの照合と変更拒否は維持 |

## 定期実行の比較試験

[0回の公式集計](https://github.com/chameleonjp-lab/chameleonjp_lab/actions/runs/51277098517) と [9回の公式集計](https://github.com/chameleonjp-lab/chameleonjp_lab/actions/runs/51282340968) をローカルで比較した。正常な増加は両方の検査が受理した。

検査用のコピーに限り、参加者数の混入、他作品へのURL変更、月別件数の欠落、作品の消失、累計を超える月別件数の5条件を個別に作った。修正前の定期実行はイレギュラーで5条件を見逃し、うさぎの星拾いでは5条件を拒否した。配信側は既に両作品で5条件を拒否しており、不正なデータの公開はなかった。修正後は定期実行も両作品で全条件を拒否した。

[回帰試験](test_spinner_schedule.py) は外部通信を使わず、初回の0件、累計・月別9件、異常5条件を両作品で検査する。ルートで `python3 release/test_spinner_schedule.py` を実行する。
