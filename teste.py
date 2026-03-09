import yfinance as yf

# Teste com um ETF e um BDR brasileiro
tickers = ["IVVB11.SA", "AVGO34.SA", "GOGL34.SA", "TSMC34.SA"]
data = yf.download(tickers, period="1d")['Close']
print(data)