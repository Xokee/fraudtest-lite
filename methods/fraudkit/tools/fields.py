"""各地区代表性字段：真实城市/区名与邮编格式 + 虚构路名；邮箱用保留域名 example.com；电话含 X 占位。"""
DATA = {
 "CN": dict(names=["王秀英","李伟","张敏","刘洋","陈静","杨磊"],
   addr=["上海市浦东新区云杉样路{n}号{m}室 200120","广州市天河区青禾样街{n}号{m}房 510620","成都市武侯区锦苑样路{n}号{m}单元 610041"],
   phone="+86 138-XXXX-{d}"),
 "TW": dict(names=["陳怡君","林志豪","黃淑芬","張家豪","李美玲","王建宏"],
   addr=["110 臺北市信義區樣松路{n}號{m}樓","407 臺中市西屯區青田樣街{n}號{m}樓","802 高雄市苓雅區海樣一路{n}號{m}樓"],
   phone="+886 9XX-XXX-{d}"),
 "HK": dict(names=["CHAN Tai Man 陳大文","WONG Siu Ming 黃小明","LEE Ka Yan 李嘉欣","CHEUNG Wai 張偉"],
   addr=["Flat {m}B, {n} Sample Harbour Road, Wan Chai, HK","Flat {m}C, {n} Specimen Street, Mong Kok, KLN","Flat {m}A, {n} Testview Road, Sha Tin, NT"],
   phone="+852 9XXX {d}"),
 "SG": dict(names=["Tan Wei Ming","Lim Hui Ling","Muhammad Irfan","Priya Raman"],
   addr=["Blk {n} Sample Ave 3, #{m}-101, Singapore 560999","{n} Specimen Road, #{m}-05, Singapore 310999"],
   phone="+65 8XXX {d}"),
 "MY": dict(names=["Ahmad bin Ismail","Nur Aisyah binti Rahman","Lim Chee Keong","Kavitha a/p Raju"],
   addr=["No. {n}, Jalan Sampel {m}, Bangsar, 59100 Kuala Lumpur","No. {n}, Jalan Contoh {m}, 47301 Petaling Jaya, Selangor"],
   phone="+60 1X-XXX {d}"),
}
ROMAN = {"王秀英":"xiuying.wang","李伟":"wei.li","张敏":"min.zhang","刘洋":"yang.liu","陈静":"jing.chen","杨磊":"lei.yang",
         "陳怡君":"yichun.chen","林志豪":"chihhao.lin","黃淑芬":"shufen.huang","張家豪":"chiahao.chang","李美玲":"meiling.li","王建宏":"chienhung.wang"}
def address(rng, region): return rng.choice(DATA[region]["addr"]).format(n=rng.randint(1,300), m=rng.randint(2,28))
def email(name, rng):
    base = ROMAN.get(name) or ".".join(w for w in name.replace("/", "").split() if w.isascii()).lower()
    return f"{base}{rng.randint(10,99)}@example.com"
def phone(rng, region): return DATA[region]["phone"].format(d=f"{rng.randint(0,9999):04d}")
