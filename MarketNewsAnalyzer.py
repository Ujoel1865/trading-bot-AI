import requests
from bs4 import BeautifulSoup

class MarketNewsAnalyzer:
    def __init__(self, fxstreet_url="https://www.fxstreet.com/markets/commodities/metals/gold", tradingeconomics_url="https://tradingeconomics.com/commodity/gold"):
        self.alpha_vantage_api_key = "O571HIHNZW7H9PMO"  # API key placed directly here
        self.fxstreet_url = fxstreet_url
        self.tradingeconomics_url = tradingeconomics_url
        self.news_data = []
        self.economic_data = []

    def fetch_alpha_vantage_news(self):
        """Fetch market news data from Alpha Vantage API with error handling."""
        url = f"https://www.alphavantage.co/query?function=NEWS_SENTIMENT&apikey={self.alpha_vantage_api_key}"
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                news = response.json().get('data', [])
                self.news_data.extend([{
                    "headline": article['headline'],
                    "timestamp": article['timestamp'],
                    "url": article['url']
                } for article in news])
            else:
                print("Alpha Vantage API returned non-200 status code.")
        except Exception as e:
            print(f"Alpha Vantage API connection error: {e}")

    def fetch_fxstreet_news(self):
        """Scrape market news data from FXStreet."""
        try:
            response = requests.get(self.fxstreet_url, timeout=10)
            soup = BeautifulSoup(response.text, 'html.parser')
            news_section = soup.find('section', {'class': 'news'})
            if news_section:
                articles = news_section.find_all('article')
                for article in articles:
                    headline = article.find('a').get_text()
                    link = article.find('a')['href']
                    self.news_data.append({'headline': headline, 'url': link})
        except Exception as e:
            print(f"FXStreet scraping error: {e}")

    def fetch_tradingeconomics_news(self):
        """Scrape latest gold-related news from TradingEconomics."""
        try:
            response = requests.get(self.tradingeconomics_url, timeout=10)
            soup = BeautifulSoup(response.text, 'html.parser')
            news_section = soup.find('div', {'id': 'news'})  # Adjust if necessary
            if news_section:
                articles = news_section.find_all('a', class_='news-title')
                for article in articles:
                    headline = article.get_text(strip=True)
                    link = "https://tradingeconomics.com" + article['href']
                    self.news_data.append({'headline': headline, 'url': link})
        except Exception as e:
            print(f"TradingEconomics scraping error: {e}")

    def analyze_news_impact(self):
        """Analyze news sentiment and provide insights."""
        news_sentiment = {"positive": 0, "neutral": 0, "negative": 0}
        for article in self.news_data:
            if 'positive' in article['headline'].lower():
                news_sentiment['positive'] += 1
            elif 'negative' in article['headline'].lower():
                news_sentiment['negative'] += 1
            else:
                news_sentiment['neutral'] += 1
        return news_sentiment

    def get_news_data(self):
        """Return collected news data."""
        return self.news_data

    def get_economic_data(self):
        """Return economic data (if fetched)."""
        return self.economic_data

# Example usage
if __name__ == "__main__":
    market_news_analyzer = MarketNewsAnalyzer()

    # Fetch news from Alpha Vantage
    market_news_analyzer.fetch_alpha_vantage_news()

    # Fetch news from FXStreet
    market_news_analyzer.fetch_fxstreet_news()

    # Fetch news from TradingEconomics (Gold section)
    market_news_analyzer.fetch_tradingeconomics_news()

    # Display news data
    print("\nCollected News Data:")
    for news in market_news_analyzer.get_news_data():
        print(news)

    # Analyze sentiment
    sentiment = market_news_analyzer.analyze_news_impact()
    print("\nNews Sentiment Analysis:", sentiment)
