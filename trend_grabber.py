import json
import requests
import feedparser
from bs4 import BeautifulSoup

def get_celebrity_trends(limit=5):
    """
    Yahoo!ニュース（エンタメカテゴリ）のRSSフィードから、最新の芸能トレンドワードを取得します。
    """
    rss_url = "https://news.yahoo.co.jp/rss/categories/entertainment.xml"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    print(f"Yahoo!ニュース RSSよりエンタメ情報を取得中: {rss_url}")
    try:
        response = requests.get(rss_url, headers=headers, timeout=15)
        if response.status_code != 200:
            print(f"RSS取得エラー (ステータス: {response.status_code})")
            return []
            
        feed = feedparser.parse(response.text)
        trends = []
        
        for entry in feed.entries[:limit * 2]:
            title = entry.title
            link = entry.link
            
            # 各エントリーのタイトルから括弧内のメディア名（スポーツ報知など）を除去して、
            # トレンドの核心をキーワードとして抽出
            keyword = title
            if "(" in title:
                keyword = title.split("(")[0].strip()
            
            trends.append({
                "keyword": keyword,
                "search_volume": "リアルタイムニュース",
                "context": f"元記事タイトル: {title}\nリンク: {link}"
            })
            
            if len(trends) >= limit:
                break
                
        return trends
    except Exception as e:
        print(f"トレンドワード取得例外エラー: {e}")
        return []

def get_aircon_suggestions(limit=5):
    """
    GoogleサジェストAPIを利用して、今「エアコン」に関してリアルタイムで検索されている
    需要の高いキーワードを取得します。
    """
    query = "エアコン "
    url = f"https://suggestqueries.google.com/complete/search?client=chrome&hl=ja&q={query}"
    print(f"Googleサジェストよりエアコン関連キーワードを取得中...")
    
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            data = response.json()
            suggestions = data[1]
            results = []
            for sug in suggestions[:limit]:
                if sug.strip() != "エアコン":
                    results.append({
                        "keyword": sug,
                        "context": "Googleの検索サジェストによるリアルタイム需要キーワード"
                    })
            return results
    except Exception as e:
        print(f"サジェスト取得中にエラーが発生しました: {e}")
        
    # バックアップ用の季節のエアコン需要キーワード
    backup_keywords = [
        {"keyword": "エアコン 試運転 やり方", "context": "夏前の必須チェック事項"},
        {"keyword": "エアコン 掃除 自分で", "context": "カビ対策・クリーニング"},
        {"keyword": "エアコン 電気代 節約", "context": "夏の光熱費対策"},
        {"keyword": "エアコン 冷えない 原因", "context": "トラブルシューティング"},
        {"keyword": "エアコン 異臭 対策", "context": "臭い消しとカビ予防"}
    ]
    return backup_keywords[:limit]

if __name__ == "__main__":
    # 単体テスト用
    print("--- 芸能・トレンドワードテスト ---")
    celebrity = get_celebrity_trends(3)
    for i, item in enumerate(celebrity, 1):
        print(f"{i}. キーワード: {item['keyword']} (取得元: {item['search_volume']}) - コンテキスト: {item['context'][:60]}...")
        
    print("\n--- エアコン需要ワードテスト ---")
    aircon = get_aircon_suggestions(3)
    for i, item in enumerate(aircon, 1):
        print(f"{i}. キーワード: {item['keyword']} - {item['context']}")
