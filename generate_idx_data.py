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
            "VWAP",
            "high",
            "low"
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
        vwap = d[8] or close_price
        
        # Posisi harga terhadap VWAP (Bandar Average Proxy)
        above_vwap = close_price >= vwap if vwap > 0 else True
        vwap_bonus = 8 if above_vwap else -8
        
        # Kalkulasi skor aliran dana gabungan (CMF + MFI + Posisi VWAP + RVOL)
        raw_score = 50 + (cmf * 75) + ((mfi - 50) * 0.35) + vwap_bonus + ((rvol - 1) * 4)
        broker_score = int(max(10, min(98, round(raw_score))))
        
        # Klasifikasi pelaku pasar tanpa kode broker tebakan
        if broker_score >= 80:
            action = "BIG ACCUMULATION"
            buyers = "Institusi / Big Money"
            sellers = "Ritel Profit Taking"
        elif broker_score >= 65:
            action = "ACCUMULATION"
            buyers = "Akumulasi Bertahap"
            sellers = "Ritel / Campuran"
        elif broker_score >= 45:
            action = "NEUTRAL / MIXED"
            buyers = "Seimbang (Ritel & Inst)"
            sellers = "Seimbang (Ritel & Inst)"
        else:
            action = "DISTRIBUTION"
            buyers = "Ritel Penampung (Dip)"
            sellers = "Big Money / Distribusi"
            
        # Estimasi Net Money Flow berbasis CMF & Posisi Close vs VWAP
        flow_factor = cmf * (1.1 if above_vwap else 0.8)
        net_val_m = round((val_traded * flow_factor) / 1_000_000_000, 2)
        net_sign = "+" if net_val_m >= 0 else ""
        smart_delta = round(max(-0.95, min(0.95, flow_factor)), 2)
        
        alert = ""
        if rvol > 2.5 and change_pct < -3.0:
            alert = "Waspada guyuran volume besar di bawah VWAP"
        elif val_traded < 500_000_000:
            alert = "Likuiditas kecil (< 500 Juta)"
            
        vwap_status = "Di atas VWAP" if above_vwap else "Di bawah VWAP"
        
        tickers_data[ticker] = {
            "brokerScore": broker_score,
            "brokerAction": action,
            "topBuyers": buyers,
            "topSellers": sellers,
            "netForeign": f"{net_sign}{net_val_m} M (Est. Flow)",
            "smartMoneyDelta": smart_delta,
            "kseiDrift": f"{vwap_status} (Rp {round(vwap)})",
            "negoCrossing": False,
            "auditAlert": alert,
            "note": f"{vwap_status} | RVOL {round(rvol, 2)}x | CMF {round(cmf, 2)} | MFI {round(mfi, 1)}"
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
