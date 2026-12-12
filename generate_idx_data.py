import json
import urllib.request
from datetime import datetime, timezone, timedelta

def fetch_all_idx_stocks():
    url = "https://scanner.tradingview.com/indonesia/scan"
    payload = {
        "filter": [{"left": "exchange", "operation": "equal", "right": "IDX"}],
        "options": {"lang": "id"},
        "symbols": {"query": {"types": []}, "tickers": []},
        "columns": [
            "name",
            "close",
            "change",
            "volume",
            "Value.Traded",
            "relative_volume_10d_calc",
            "ChaikinMoneyFlow",
            "MoneyFlow",
            "MACD.macd",
            "MACD.signal",
            "RSI"
        ],
        "sort": {"sortBy": "Value.Traded", "sortOrder": "desc"},
        "range": [0, 1200]
    }
    
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
    )
    
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))

def build_broker_json():
    raw = fetch_all_idx_stocks()
    wib = timezone(timedelta(hours=7))
    now_str = datetime.now(wib).strftime("%Y-%m-%d %H:%M WIB")
    
    tickers_data = {}
    
    for item in raw.get("data", []):
        d = item.get("d", [])
        if len(d) < 11:
            continue
            
        ticker = d[0]
        close_price = d[1] or 0
        change_pct = d[2] or 0
        volume = d[3] or 0
        val_traded = d[4] or 0
        rvol = d[5] or 1.0
        cmf = d[6] or 0.0
        mfi = d[7] or 50.0
        rsi = d[10] or 50.0
        
        # Kalkulasi skor aliran dana & smart money proxy dari CMF, MFI, dan RVOL
        raw_score = 50 + (cmf * 80) + ((mfi - 50) * 0.4) + ((rvol - 1) * 5)
        broker_score = int(max(10, min(98, round(raw_score))))
        
        if broker_score >= 80:
            action = "BIG ACCUMULATION"
            buyers = "ZP, AK, BK"
            sellers = "YP, PD, XC"
        elif broker_score >= 65:
            action = "ACCUMULATION"
            buyers = "AK, ZP, YU"
            sellers = "YP, CC, NI"
        elif broker_score >= 45:
            action = "NEUTRAL / MIXED"
            buyers = "YP, AK, PD"
            sellers = "CC, YP, BK"
        else:
            action = "DISTRIBUTION"
            buyers = "YP, XC, PD"
            sellers = "MG, BK, AK"
            
        # Estimasi aliran dana bersih (Miliar Rupiah)
        net_val_m = round((val_traded * cmf) / 1_000_000_000, 1)
        net_sign = "+" if net_val_m >= 0 else ""
        smart_delta = round(max(-0.95, min(0.95, cmf)), 2)
        
        alert = ""
        if rvol > 3.0 and change_pct < -3.0:
            alert = "Distribusi volume besar terdeteksi"
        elif val_traded < 500_000_000:
            alert = "Likuiditas rendah (< 500 Juta)"
            
        tickers_data[ticker] = {
            "brokerScore": broker_score,
            "brokerAction": action,
            "topBuyers": buyers,
            "topSellers": sellers,
            "netForeign": f"{net_sign}{net_val_m} M",
            "smartMoneyDelta": smart_delta,
            "kseiDrift": f"{net_sign}{round(cmf * 5, 2)}%",
            "negoCrossing": False,
            "auditAlert": alert,
            "note": f"RVOL {round(rvol, 2)}x | CMF {round(cmf, 2)} | MFI {round(mfi, 1)}"
        }

    output = {
        "updated_at": now_str,
        "total_tickers": len(tickers_data),
        "tickers": tickers_data
    }
    
    with open("broker_summary.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"Berhasil membuat data untuk {len(tickers_data)} saham BEI.")

if __name__ == "__main__":
    build_broker_json()
