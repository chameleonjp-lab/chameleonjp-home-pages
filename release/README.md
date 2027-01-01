# カメレオンJPの公開手順

[ホーム](https://chameleonjp.com/)・[実験場](https://chameleonjp.com/chameleonjp_lab/)・[設定と記録の引き継ぎ](https://chameleonjp.com/settings/)

## 記録を守る仕組み

各作品の通常のアドレスにゲーム本体を配信し、初回からそのまま開きます。以前の play.html も同じゲームを読み込み、部屋番号や言語、ページ内の位置を保ちます。start.js は以前の画面が端末に残っている場合だけ使います。ゲームの開始時に遊ぶサイトの選択を読み書きしません。

公開先・起動先・共有先は https://chameleonjp.com です。設定と /continue/ は同じ内容を表示します。保存済みの引き継ぎファイルは /chameleonjp_lab/records/ から復元できます。既存の記録は上書きしません。別のドメインのブラウザ内にのみ残っている記録や未送信の結果は自動移行できません。

## 配信

- 公開元は gh-pages ブランチの GitHub Actions です。公開用のホームと、このディレクトリの検査・組み立て処理を使います。配信対象は生成した _site だけです。PRの検証処理では配信しません。
- 非掲載の作品を含む60作品・66モードの配信先を確認します。カメレオン診断とアルク教も同じドメインで開きます。2ページの画像とデータは files-support.json で照合します。
- 作品は公開済みの配信ファイルを対象に、files-*.json の一覧と SHA-256 で内容を照合します。古い一覧のまま公開元が更新されたときは再配信を停止します。変更された作品の依存ファイルやサムネイル、記録の互換性を確認してから一覧を更新します。制作元の更新だけでは新サイトのゲーム本体やホームは更新されません。
- 集計・ランキングの先頭ページは同じドメインの静的ファイルから読みます。配信時に public_boards.mjs で実験場の公開用エクスポート処理を呼び、公開可能な項目だけを一時フォルダで検証します。ランキングデータはGitに保存しません。後続ページは必要なときだけ公開APIから読みます。

## イレギュラー

[イレギュラー](https://chameleonjp.com/irregular/) は[作品の main](https://github.com/chameleonjp-lab/irregular/tree/main) にマージされた版を直接配信します。実験場のアクション欄と作品一覧に15言語で掲載します。プレー回数だけを表示し、ランキングや参加者数は表示しません。
更新時は `irregular.json` のコミットと配信ファイルごとの SHA-256 を一緒に更新します。公開前にアーカイブと組み立て結果を検査し、公開後に入口と全ファイルを照合します。

ゲーム側は、開始・保存から再開・死亡後のコンティニュー・ボス戦後の手動コンティニュー・クリア後の再挑戦のたびに、別のIDで共通の送信処理に渡します。自動周回と一時停止からの復帰は数えません。未送信のIDは再送しても重複計上しません。

`irregular_lab.py` はうさぎの星拾いの掲載処理に続けて一覧、ガイド、共通送信処理を更新します。作品ごとに分けたカウンターが詳細を開いている時だけ回数を確認します。集計ファイルへの初回反映前でも掲載でき、一度載った集計は以降の更新で消せません。

## 置き配トラップの公開版

[置き配トラップの公開版](https://github.com/chameleonjp-lab/porch_pirate/commit/a79a73f0cd2d016e256f96c06d1f45e2f105edd2) と [実験場の公開用ファイル](https://github.com/chameleonjp-lab/chameleonjp_lab/commit/185a72573d3747531e51f900d11c8f0f300a8701) を組み合わせます。ゲームは従来の記録を読み込み、「愛の手」購入後は保存形式7、「呼んでみた」以降は形式8を使います。「ずっと一緒」で初めてクリアした日からは、クリア日とエンディングの進行状態を形式9で保存します。実験場の記録引き継ぎ機能は別管理です。新しい形式を引き継げるかは、実験場側の対応をご確認ください。

置き配トラップのPRでは公開先を https://chameleonjp.com/porch_pirate/ に統一します。旧ドメインと旧ページは公開先・確認先に使いません。ゲーム本体をmainにマージしたら、公開保留の指定がない限りこのリポジトリで新ドメインの更新まで進めます。ゲーム側でマージした版のテストを実行し、空の出力先に `node tools/pages.mjs https://chameleonjp.com/porch_pirate/` で配信ファイルを作ります。`publish.py` の `PORCH_REVISION` とこのページのリンクを更新し、`files-porch.json` をその配信ファイルだけで作り直します。各キーは `porch_pirate/` から始め、値にはファイルのSHA-256を使います。確認専用の画面・操作・動画は含めません。

公開用のPRで、他作品の指定に変更がないことと、全作品の組み立て検査の合格を確認します。取り込み後は検査済みの版を `gh-pages` に反映し、公開完了後にhttps://chameleonjp.com/porch_pirate/ で入口、ゲーム本体、追加素材を照合します。

置き配トラップの公開・共有先は https://chameleonjp.com/porch_pirate/ に統一しています。旧ブックマークは言語指定だけを引き継ぎ、ここに移動します。監視を始めるたびに実験場の共通処理に開始を渡します。ページ表示、朝昼夜の切り替えや一時停止からの復帰は数えません。回数は公開集計の更新時に反映されます。

## 実験場の公開とプレイ回数

ビルドの入力は chameleonjp.com の公開済みファイルと GitHub の原本です。移行前の文字列を含む原本も従来の SHA-256 で照合し、完成後に全ファイルを再検査します。旧ドメインに接続して取得する工程はありません。

実験場の集計ワークフローは毎時17分に実行を予約します。公式データブランチの集計と生成記録が一致し、公開版より新しく、件数の検査に合格した場合に、既存の定期確認から配信を起動します。GitHub Actions の混雑などで実行は遅れることがあります。配信後に [新ドメインの公開集計](https://chameleonjp.com/chameleonjp_lab/public-stats.json) の SHA-256 を配信ファイルと照合します。

実験場の集計時刻は generated_at です。ゲーム詳細の作品速報は、個別の公開APIから取得するため表示時刻が異なります。

## タッケウの公開版

配信元で差し替えられたHTMLとビルド済みスクリプトは、`PREVIOUS_GAME` に指定した公開済みの2ファイルを参照します。公開処理で加えた履歴更新と指定位置のURL置換を戻し、元の一覧と完全一致した場合だけ再利用します。公開済みのファイルも配信元のファイルも一致しない場合は停止します。タッケウの次回更新時はこの2件の指定を削除してから、新しいファイル一覧全体を確認します。

## 確認

Python 3・Node.js 22以降・curl を使います。publish.py の出力は検証用の元データです。GitHub Pages のワークフローで全作品、集計の順に検証した後、counts_browser_origin.py が canonical.py を呼び出して公開版を作ります。配信後に実際の送信コードやランキングを確認します。verify.py で新ドメインの各入口と引き継ぎファイルも確認できます。

再配信時も canonical.json の変更前・変更後・原本の SHA-256 を照合します。原本は chameleonjp_lab #313 と liquid_reversi #53 です。プレイ回数だけを数えられる開始は日別累計で送信します。対戦や得点とひも付く開始、旧形式で保存済みの再送は元のIDを維持します。

### ホームの広告と共有画像の検査

ホームと実験場では広告を読み込む処理だけを共用します。ホームの広告タグは `render.py` の `home_with_ad`、実験場の広告タグは実験場本体の `#supporterAd` に指定します。スマホは320×100、PCは728×90です。変更時には両方のページでタグと表示を確認します。実験場の定期公開が追いつくまでは、指定した版の実験場から集計用の公開ページを再現し、同じ照合値に一致する場合だけ使います。音楽は初期オンで、ブラウザが再生を許可するまで音源の読み込みを待ちます。

Python版PlaywrightとChromium、WebKitを使える環境で、組み立て後に `python3 release/test_home.py _site` を実行します。広告タグが子画面に書き込み、そこから画像などを読み込めること、親ページと端末のゲーム記録を読めないこと、端末別の広告サイズ、画面回転、読み込み失敗時の動作、共有画像、ミュート操作を確認します。通信は手元のファイルと模擬広告だけで完結します。

## ヘッドスピナーの掲載と配信

[ヘッドスピナー](https://chameleonjp.com/head_spinner/) は他の55作品とは別にビルドし、実験場の「アクション」と作品一覧に掲載します。集計するのは2026年12月18日23時25分（日本時間）以降のプレイ開始回数です。ランキングには接続しません。

[ゲーム本体](https://github.com/chameleonjp-lab/head_spinner) の main への push 検査が成功すると、ゲーム側から公開側の main にある「Check Head Spinner release」に通知します。通知の成否にかかわらず5分間隔でも確認します。混雑時には遅れることがあります。手動で再確認する場合も、Actions から同じ処理を main で実行します。

毎回、ゲームの最新 main と公開側の最新 gh-pages の組を選び直します。検査結果がまだない場合や、組み立て中に再検査が始まった場合は公開を保留し、次の確認で再判定します。検査の失敗・取消や照合用の応答の異常はエラーとして扱います。公開済みの判定には両コミットと配信記録の SHA-256 に対応する Pages の公開後照合ジョブの成功が必要です。直近20件に該当する記録がなければ、さらに古い実行履歴も確認します。

変更時は両ブランチで `python3 -B release/test_spinner_schedule.py` を実行します。gh-pages の PR では同じオフライン検査内で `python3 release/test_catalog.py` も実行し、版ごとの JS・CSS のキャッシュキーを確認します。

gh-pages の `.github/workflows/pages.yml` と `release/spinner_schedule.py` を先に確認・反映し、`git hash-object .github/workflows/pages.yml release/spinner_schedule.py` の結果を main の `.github/workflows/head-spinner.yml` の workflow と helper に順に照合します。不一致の間は送信を停止します。差し戻しも同じ順序で、対象の変更と対応する固定値を一緒に戻します。過去の公開成果物は再利用しません。

公開処理は版を固定して Git から直接ファイルを取り出します。ゲーム側のコードを公開用の権限で実行しません。対象は index.html、style.css、src、assets に限定し、リンク先と必須素材を検査します。検査中や失敗時は配信済みの版を維持します。他作品の公開時にもこの手順を通し、ヘッドスピナーの消失を防ぎます。

[公開版の記録](https://chameleonjp.com/head_spinner/release.json) にはコミットと各ファイルの SHA-256 を記載します。公開後にこの記録とゲームの全配信ファイルを新ドメインで照合します。

## Head Spinner 継続配信の照合

gh-pages 向け。#43 の空の .nojekyll の確認と Liquid #52 の3点照合を維持する。#44 は fe42a3f の直後かつ 952955c 専用。こちらは #44 と同じ成果物 16949908148 由来の対象外カタログ値を使い、ゲーム側の更新ごとに検査した Git の各ファイルを基準にする。#44 と同時に適用しない。#44 が先に入る場合は新しい gh-pages で再照合して競合を解消する。

spinner-20261216.json はゲーム Git の 5ff282b → 952955c を collect で取り出した差分。値は順に旧・新 SHA-256、null は不存在。配信資材28→32、追加4、削除0、内容変更13、別に生成した release.json が変更。新しい manifest の照合値は失敗ジョブ 153337698089 と一致する。サイト全体の実物の差分とは区別する。公開成果物の対象外1,637本の基準値は #44 から引用した。PRの組み立てで再照合する。

python3 release/test_catalog.py で正例・拒否例を実行。通常の publish.py と head_spinner.py package の後で、package 出力の digest を EXPECTED に指定し python3 release/catalog.py で確認する。対象外の正当な更新は別途、承認された全差分を照合してから対象外カタログを更新する。根拠なく組立結果に合わせない。main の定期確認や公開権限の変更はない。

### 配信成果物との実比較

[PR #45 の比較ジョブ](https://github.com/chameleonjp-lab/chameleonjp-home-pages/actions/runs/49820980571/job/153502962953) で release/compare_site.py を実行。16949908148 のZIPのSHA-256を検査し、前回配信1,666件の全件照合値が #43 の 8754b32e… と一致。上の18パスのほか、空の .nojekyll （梱包外）と chameleonjp_lab/public-stats.json の差を発見した。調査当時の失敗ジョブの中間出力自体は公開されていない。

* 配信済み統計 01b087ea3bc9fc9ec3a194f9687c9a89bd4658b3d34d36980ea73bd5a29cadd2
* 比較ジョブで従来処理が取得した統計 ad3811512770e867589669f1cd9b17574d6867d2fee14927d86200c59b30211d

この配信は --preserve-stats で新ドメインの承認済み統計を維持し、既存の構造検査にも通す。対象外カタログの検査から統計を除外しない。別途統計を更新するときにはこの固定値と対象外全件を再審査する。比較用アーカイブは期限付きのため継続検査はダウンロードに依存しない。

## うさぎの星拾い

[うさぎの星拾い](https://chameleonjp.com/usagi_no_hoshihiroi/) は実験場のアクション欄と作品一覧から開けます。開始・やり直し・もう一度の操作ごとに新しいIDで1回を記録し、首獲り百姓と同じキューで送信します。実験場の詳細画面ではプレー回数だけを表示し、ランキングや参加者数は表示しません。release/usagi.json には作品のコミットと、index.html・assets・src・styles・vendor・licenses の各ファイルの SHA-256 を指定します。更新時は作品で `npm run text` とローカル配信上の `npm run check` を実行し、共有画像と遊び方を確認します。

公開側では `python3 -B release/test_catalog.py` で検査します。配信時は固定版のアーカイブから照合済みファイルだけを配置し、公開後は入口・共有用JPEG・主要なスクリプトと素材の内容を照合します。

## 12月26日のサンタの手動公開

[12月26日のサンタ](https://chameleonjp.com/santa_flyingdisc/) は作品側での自動公開を行いません。更新時は[作品リポジトリ](https://github.com/chameleonjp-lab/santa_flyingdisc)のマージ済みコミットと、検証した index.html、css、js、assets、vendor のファイルごとの SHA-256 を release/santa.json に指定して gh-pages 宛てのPRで反映します。実験場のアクション欄と作品一覧に掲載し、開始と再挑戦を1回ずつ集計します。詳細画面にはプレイ回数だけを表示します。公開後は正規URLの入口と共有用サムネイルを含む全配信ファイルを照合します。

## Nail Studio の手動公開

[Nail Studio](https://chameleonjp.com/my_nail_is/) は[作品側](https://github.com/chameleonjp-lab/my_nail_is)で確認してマージした版の dist だけを配信します。更新時は `release/nail_art.json` に対象のコミットと配信する60ファイルの SHA-256 を記載し、gh-pages 宛ての PR で照合します。左右の手と寸法、図鑑、見本の画像、動画2本、検証ページ、Three.js のライセンスに加え、動画の操作欄用の `film-controls.css` と `sets/` の9作品分の画像を含みます。各作品の一覧用の縮小画像と4つの状態を収めた詳細画像を、それぞれ照合します。立体デザインの見本は `tips/0.webp` から `tips/24.webp` までの25枚です。

配信前に `python3 -B release/test_catalog.py NailStudio` で一覧の過不足、内容の不一致、公開後の照合処理を検査します。全ファイルが一致した場合だけ配信対象に加えます。公開後は GitHub Pages の「Verify Head Spinner release」で入口、全60ファイルと旧URLの転送ページを再照合します。旧URLの /nail_art/ からはクエリと作品IDを保って新しいページへ移動します。ドメインと保存領域は共通です。作品側の Pages、実験場への掲載、集計は設定しません。

## スロウタンケの公開

[スロウタンケ](https://chameleonjp.com/sruatnec/) は[ゲーム本体](https://github.com/chameleonjp-lab/sruatnec)の main にマージした版から、dist 内の144ファイルだけを配信します。エディターや開発用のツールは配信しません。更新時はマージ後のコミットとファイルごとの SHA-256 を `release/sruatnec.json` に記載し、ファイルの構成を変えたときは `release/sruatnec.py` の一覧を合わせます。

`python3 -B release/test_catalog.py Sruatnec` で配信範囲と照合処理を確認します。gh-pages への反映後は GitHub Pages の検証で、入口と144ファイルすべてを新ドメインから読み直します。

実験場のアクション欄と作品一覧には15言語の紹介を掲載します。通常レースのスタート合図とミニゲームの走り出しを、再挑戦も含めて作品単位で集計します。閲覧・再開・自動走行は含みません。詳細ではプレイ回数だけを表示します。

## Oh My God の公開

[Oh My God](https://chameleonjp.com/ohmygod/) は[ゲーム本体](https://github.com/chameleonjp-lab/ohmygod)の main にマージした版から、dist の23ファイルだけを配信します。9人分の音声、9場面の最初の画像、画面と動作に必要なファイルを含みます。テストと開発記録は配信対象外です。

更新時はマージ後のコミットと各ファイルの SHA-256 を `release/ohmygod.json` に記録します。構成が変わった場合は `release/ohmygod.py` のファイル一覧も照合します。`python3 -B release/test_catalog.py OhMyGod` で配信範囲を検査し、公開後には入口と23ファイルを新ドメインから再取得して確認します。

## 除夜の鐘の公開

[煩悩滅却の一打　除夜の鐘](https://chameleonjp.com/bonnoumekkyaku_joyanokane/) は [ゲーム本体](https://github.com/chameleonjp-lab/bonnoumekkyaku_joyanokane) の main にマージした版を使います。配信する61ファイルとコミットを joya.json に固定し、joya.py で照合します。Sites 専用の演出確認ボタンや開発用のテストは配信しません。

実験場の「タイミング」と作品一覧に15言語で掲載します。センサーの確認を終え、利用者が綱を引いた時点で一打につき1回と数えます。再挑戦でも同じです。許可の確認、画面の復帰、結果の再表示、画像の共有では加算しません。共通の送信処理で同じ開始記録の重複を防ぎ、実験場には回数だけを掲載します。

更新時は python3 -B release/test_catalog.py と python3 -B release/test_refresh_counts.py を実行します。公開後はゲームのトップと61ファイル、実験場の作品詳細と公開集計を照合します。

## 字幕チャレンジの公開

[字幕チャレンジ](https://chameleonjp.com/jimaku_challenge/) は[ゲーム本体](https://github.com/chameleonjp-lab/jimaku_challenge)の main にマージした版から、dist 内の89ファイルだけを配信します。ニュース動画23本、音声確認用の短い音声、画像、画面、字幕・採点・保存・広告の処理、動画ライブラリとライセンスを含みます。15言語の画面、14言語の吹替音声と採点用原稿、結果に表示する日本語の原稿、速報音と音声クレジットも配信します。選んだ言語だけを読み込みます。検査用ページは配信しません。

更新時は release/jimaku.json にコミットと各ファイルの SHA-256 を記録し、構成が変わる場合は release/jimaku.py の一覧と照合します。公開前は python3 -B release/test_catalog.py Jimaku、公開後は python3 -B release/jimaku.py で、入口と全ファイルの内容と配信形式を確認します。
