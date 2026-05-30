import os
import json
import argparse
from datetime import datetime

# 自作モジュールのインポート
import trend_grabber
import researcher
import writer
import publisher

def load_config():
    """
    config.json設定ファイルを読み込みます。
    """
    config_path = "config.json"
    if not os.path.exists(config_path):
        print(f"エラー: 設定ファイル {config_path} が見つかりません。")
        return None
        
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"設定ファイルの解析エラー: {e}")
        return None

def extract_keyword_with_llm(title, api_key):
    """
    ニュースのタイトルから、主役となる「芸能人・有名人の名前」または「核心キーワード」を抽出します。
    """
    import google.generativeai as genai
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('models/gemini-flash-latest')
    
    prompt = (
        f"以下のニュースタイトルから、主役となっている「人物名（芸能人や有名人）」または「最も重要な核心的な固有名詞（グループ名、イベント名など）」を【名前のみ】1つだけ抽出してください。\n"
        f"余計な説明や記号、感嘆符などは一切含めず、純粋なキーワードだけを出力してください。\n\n"
        f"【ニュースタイトル】: {title}"
    )
    try:
        response = model.generate_content(prompt)
        keyword = response.text.strip()
        for char in ['「', '」', '『', '』', '【', '】', '"', "'", '・']:
            keyword = keyword.replace(char, '')
        return keyword
    except Exception as e:
        print(f"LLMによるキーワード抽出失敗: {e}")
        return title.split("「")[0].split("、")[0][:15].strip()

def main():
    parser = argparse.ArgumentParser(description="トレンド＆ニッチブログ自動執筆・投稿システム")
    parser.add_argument(
        "--site", 
        required=True, 
        choices=["trend_blog", "aircon_blog"], 
        help="投稿先の対象サイトキーを指定します (config.json内のキー名)"
    )
    parser.add_argument(
        "--status", 
        default="draft", 
        choices=["draft", "publish", "future"], 
        help="投稿ステータス (draft: 下書き, publish: 公開, future: 予約投稿)"
    )
    parser.add_argument(
        "--schedule", 
        default=None, 
        help="予約投稿時の日時を指定します。フォーマット: 'YYYY-MM-DD HH:MM:SS'"
    )
    parser.add_argument(
        "--keyword", 
        default=None, 
        help="特定のキーワードを強制指定する場合に指定します。省略時は自動抽出されます。"
    )
    
    args = parser.parse_args()
    
    config = load_config()
    if not config:
        return
        
    # APIキーの検証
    gemini_key = config.get("GEMINI_API_KEY", "")
    if not gemini_key or gemini_key == "YOUR_GEMINI_API_KEY_HERE":
        print("\n" + "="*60)
        print("【重要】Gemini APIキーが設定されていません。")
        print("config.json 内の 'GEMINI_API_KEY' に正しいAPIキーを入力してください。")
        print("="*60 + "\n")
        return

    # 指定されたサイトの設定を取得
    site_config = config.get("SITES", {}).get(args.site)
    if not site_config:
        print(f"エラー: 指定されたサイト '{args.site}' の設定が config.json に存在しません。")
        return

    # 予約投稿日時の解決（指定がない場合は自動計算）
    schedule_date = args.schedule
    if args.status == "future" and not schedule_date:
        print("📅 予約日時の指定がないため、次の予約枠を自動的に計算しています...")
        schedule_date = publisher.get_next_schedule_date(site_config)
        print(f"⏰ 自動設定された予約日時: {schedule_date}")

    site_type = site_config.get("type", "trend")
    
    print("\n==================================================")
    print(f"🚀 ブログ自動化ワークフローを開始します (対象サイト: {args.site})")
    print("==================================================")
    
    # 1. キーワード選定（手動指定または自動取得）
    keyword = args.keyword
    if not keyword:
        print("📢 キーワードを自動選定中...")
        if site_type == "trend":
            trends = trend_grabber.get_celebrity_trends(limit=1)
            if trends:
                news_title = trends[0]["keyword"]
                print(f"📰 トレンドニュースを検出: '{news_title}'")
                print("🧠 AIでニュースタイトルから人物名/核心キーワードを抽出しています...")
                keyword = extract_keyword_with_llm(news_title, gemini_key)
                print(f"✨ 抽出された検索キーワード: '{keyword}'")
        else: # niche_aircon
            suggestions = trend_grabber.get_aircon_suggestions(limit=1)
            if suggestions:
                keyword = suggestions[0]["keyword"]
                print(f"✨ エアコン需要サジェストワードを検出: '{keyword}'")
                
        if not keyword:
            print("エラー: トレンドキーワードの自動取得に失敗しました。")
            return
    else:
        print(f"📍 指定されたキーワードを使用します: '{keyword}'")
        
    # 2. Web情報収集（リサーチエージェント）
    print(f"\n🔍 Web検索と情報収集を実行中 (クエリ: '{keyword}')...")
    research_summary = researcher.gather_information(keyword)
    if not research_summary:
        print("警告: 関連情報をWebから取得できませんでした。既存の知識のみで執筆します。")
        
    # 3. 高品質記事執筆（ライターエージェント）
    print("\n📝 AIによる記事執筆を開始します...")
    article = writer.generate_article(site_type, keyword, research_summary, gemini_key)
    
    print("\n--- 生成された記事 ---")
    print(f"タイトル: {article.get('title')}")
    print(f"メタディスクリプション: {article.get('meta_description')}")
    print(f"タグ: {', '.join(article.get('tags', []))}")
    print(f"本文サイズ: {len(article.get('content', ''))} 文字 (HTML形式)")
    
    # WordPress接続設定確認
    if site_config["url"].startswith("https://your-"):
        print("\n" + "="*60)
        print("【確認完了】記事は無事に生成されました！")
        print("現在 config.json のWordPress接続設定がデフォルト値のままです。")
        print("実際のWordPressに投稿するには、config.json にブログのURLや")
        print("アプリケーションパスワードを正しく設定した上で実行してください。")
        print("="*60)
        
        preview_filename = f"preview_{keyword.replace(' ', '_')}.html"
        with open(preview_filename, "w", encoding="utf-8") as pf:
            pf.write(f"<h1>{article.get('title')}</h1>\n")
            pf.write(f"<!-- Description: {article.get('meta_description')} -->\n")
            pf.write(f"<!-- Tags: {', '.join(article.get('tags', []))} -->\n\n")
            pf.write(article.get('content', ''))
        print(f"\nプレビュー用のHTMLファイルを保存しました: {preview_filename}")
        return
        
    # 4. WordPressへの出稿（投稿エージェント）
    print("\n📤 WordPressへの投稿中...")
    publish_result = publisher.publish_to_wordpress(
        site_config=site_config,
        title=article.get("title"),
        content=article.get("content"),
        meta_description=article.get("meta_description"),
        tag_names=article.get("tags", []),
        status=args.status,
        schedule_date=schedule_date
    )
    
    if publish_result.get("success"):
        print("\n==================================================")
        print("🎉 すべてのプロセスが完了しました！")
        print(f"URL: {publish_result.get('link')}")
        print("==================================================")
    else:
        print("\n❌ WordPress投稿でエラーが発生しました。")

if __name__ == "__main__":
    main()
