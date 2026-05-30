import requests
from bs4 import BeautifulSoup
import urllib.parse
import time

def search_web(query, num_results=3):
    """
    DuckDuckGo HTML検索を利用して、APIキーなしでWeb検索結果を収集します。
    """
    encoded_query = urllib.parse.quote(query)
    url = f"https://html.duckduckgo.com/html/?q={encoded_query}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    print(f"Web検索を実行中: '{query}'")
    try:
        response = requests.get(url, headers=headers, timeout=15)
        if response.status_code != 200:
            print(f"検索エラー (ステータスコード: {response.status_code})")
            return []
            
        soup = BeautifulSoup(response.text, "html.parser")
        results = []
        
        # DuckDuckGo HTML版の結果クラス
        search_links = soup.find_all("a", class_="result__snippet")
        for link in search_links[:num_results]:
            parent = link.find_parent("div", class_="result__body")
            if not parent:
                continue
                
            title_el = parent.find("a", class_="result__title")
            title = title_el.get_text(strip=True) if title_el else "無題"
            url_href = title_el["href"] if title_el and "href" in title_el.attrs else ""
            
            # リダイレクトURLのクレンジング
            if url_href.startswith("//duckduckgo.com/l/?uddg="):
                parsed = urllib.parse.urlparse(url_href)
                queries = urllib.parse.parse_qs(parsed.query)
                if "uddg" in queries:
                    url_href = queries["uddg"][0]
            
            snippet = link.get_text(strip=True)
            
            results.append({
                "title": title,
                "url": url_href,
                "snippet": snippet
            })
            
        return results
    except Exception as e:
        print(f"検索例外エラー: {e}")
        return []

def scrape_page_content(url, max_chars=1500):
    """
    指定されたURLのWebページからテキスト本文を抽出します。
    """
    if not url:
        return ""
        
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    print(f"ページの内容を取得中: {url}")
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            # エンコーディングの自動検出
            response.encoding = response.apparent_encoding
            soup = BeautifulSoup(response.text, "html.parser")
            
            # 不要なタグの削除
            for script in soup(["script", "style", "nav", "footer", "header", "iframe"]):
                script.decompose()
                
            text = soup.get_text()
            # 余分な改行や空白のクレンジング
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            clean_text = "\n".join(chunk for chunk in chunks if chunk)
            
            return clean_text[:max_chars]
    except Exception as e:
        print(f"スクレイピングエラー ({url}): {e}")
        
    return ""

def gather_information(keyword):
    """
    キーワードに関して検索を行い、本文スクレイピングも含めた要約情報を返します。
    """
    search_results = search_web(keyword, num_results=3)
    research_summary = []
    
    for i, res in enumerate(search_results, 1):
        # 1位と2位の記事はディープスクレイピングを実行
        full_content = ""
        if i <= 2:
            time.sleep(1) # マナー用のウェイト
            full_content = scrape_page_content(res["url"])
            
        research_summary.append({
            "rank": i,
            "title": res["title"],
            "url": res["url"],
            "snippet": res["snippet"],
            "full_content": full_content
        })
        
    return research_summary

if __name__ == "__main__":
    # 単体テスト用
    keyword = "エアコン 試運転 時期"
    info = gather_information(keyword)
    print(f"\n--- 検索結果要約 ({keyword}) ---")
    for item in info:
        print(f"順位: {item['rank']}")
        print(f"タイトル: {item['title']}")
        print(f"URL: {item['url']}")
        print(f"スニペット: {item['snippet']}")
        print(f"本文抜粋 (先頭100文字): {item['full_content'][:100]}...")
        print("-" * 30)
