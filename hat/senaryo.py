"""Günün senaryosu: Gemini (ücretsiz) uzman kurallarıyla vuruş vuruş anlatım + tasarım kararları yazar.
Gemini yoksa ya da kurallara uymazsa kural tabanlı yedek senaryo kullanılır (yayın durmaz)."""
from __future__ import annotations

import json
import random
import re

import acilis
import strateji
from ortak import ICERIK, gunluk, json_sor, oku

KAPANIS = {
    "kartvizit": "Her gün yeni bir firma, yeni bir tasarım! Sıradaki kartvizit senin olsun: yorumlara firma adını ve sektörünü yaz, en çok beğeni alan kazanır!",
    "web": "Her gün yeni bir firma, yeni bir site! Sıradaki web sitesi senin olsun: yorumlara firma adını ve sektörünü yaz, en çok beğeni alan kazanır!",
}
# 2026-11-25 kullanıcı: "espri ve bilgi mizahını genişlet, aynı konulara sıkışma, viral olsun". Son bölümlerin çoğu
# "X font seçsek Y sanılırdı" kalıbındaydı → her bölüm iki FARKLI mizah türüyle yazılır; tür son 2 bölümde tekrar etmez.
MIZAH = {
    "bilgi": "BİLGİ MİZAHI: uzman-kurallari.md 'Bilgi havuzu'ndan gerçek bir bilgi + tebessüm (ör. 'Karekod aslında Japonya'da araba parçası saymak için icat edildi; şimdi dönerin menüsünü sayıyor.'). Havuz dışı bilgi ve rakam uydurma.",
    "esnaf_repligi": "ESNAF REPLİĞİ: o sektörün her gün duyulan gerçek cümlesi ('Abi bir bakar mısın, sadece uçlarından', 'Usta bu araba ne zaman çıkar?') ve tasarımın buna cevabı.",
    "mini_sahne": "MİNİ SAHNE: iki kısa cümlelik müşteri-esnaf diyaloğu ('Müşteri: Açık mısınız? Siteci Abi: Sitede yazıyor kardeşim, sabah sekiz.').",
    "abarti": "TATLI ABARTI: tasarımın etkisini sevimli abartmak ('O kadar parlak ki kartı güneş gözlüğüyle verin.').",
    "uclemeli": "ÜÇLEME: iki normal öğe, üçüncüsü sürpriz ('Telefon, adres ve... annenizin yemek yedin mi sorusu yok.').",
    "kelime_oyunu": "KELİME OYUNU: sektörün kendi kelimesiyle çift anlam ('Lastikçiye köşesi yuvarlak kart; yolda patlak olmasın.'). Zorlamaysa başka tür seç.",
    "beklenti_kirma": "BEKLENTİ KIRMA: cümle bir yöne gider, son kelime ters köşe yapar ('Bu sitede her şey var: menü, harita, bir de... bayatlamayan ekmek.').",
}
# 2026-12-09 kullanıcı: "sürekli aynı espriler, aynı şablonlar; girişte hep aynı yanlışları yapıp dikkat çektiğini sanıyor".
# → (1) HİKÂYE AKIŞI döner: yanlış font/renk/fotoğraf esprisi (yanlis_duzelt) en fazla dört bölümde bir; diğer bölümler
#   gerekçe, müşteri gözü, iki aday, esnafın sesi akışlarıyla kurulur (şablonlar bu akışlarda yanlış sahnesini çizmez).
# (2) AÇILIŞ TİPİ döner (son 4 bölümde tekrar yok), "Bugünün örnek firması…" açılışı yasak. (3) Kapanış cümlesi döner.
AKIS = {
    "kartvizit": {
        "yanlis_duzelt": {"ad": "YANLIŞ → DOĞRU: ekranda önce bilerek yanlış yazı tipi (Comic Sans) ve yanlış renk denenir, espriyle düzeltilir.",
                          "font": ["'Önce yazı tipi.' gibi kısa cümle", "yanlış yazı tipi (Comic Sans) ekranda; bunun esprisi sektöre bağlı ('X değil Y sanılırdı' kalıbı YASAK)", "doğru yazı tipine geçişi anlatan kısa cümle"],
                          "renk": ["'Renk...' gibi kısa cümle", "sektöre hiç uymayan renk ekranda (yanlis_renk_ad ile birebir aynı renk); espri yanlış fonttakinden FARKLI bir mekanizmayla", "doğru renkleri söyleyen kısa cümle"]},
        "neden_bu": {"ad": "GEREKÇE: her tasarım kararı bu sektöre özgü somut bir nedenle anlatılır; izleyici bir şey öğrenir. Yanlış seçim gösterisi YOK, Comic Sans adı geçmez.",
                     "font": ["yazı tipi kararını açan kısa cümle", "bu sektörde kartın nerede, nasıl okunduğuna dayalı somut gerekçe (ör. yağlı elle, loş dükkânda, uzaktan)", "seçimi bağlayan kısa cümle"],
                     "renk": ["renk kararını açan kısa cümle", "rengin bu sektördeki işi (güven, iştah, dikkat, sakinlik); rakam ve istatistik uydurma", "seçilen renkleri söyleyen kısa cümle"]},
        "musteri_gozu": {"ad": "MÜŞTERİ GÖZÜ: her karar, kartı eline alan müşterinin gözünden anlatılır (ilk iki saniyede ne arar, kart nerede durur). Yanlış seçim gösterisi YOK.",
                         "font": ["kart müşterinin eline geçiyor gibi kısa cümle", "müşterinin ilk baktığı şey ve yazı tipinin bunu nasıl kolaylaştırdığı", "kısa sonuç cümlesi"],
                         "renk": ["kartın duracağı yer (cüzdan, buzdolabı, torpido, kasa yanı)", "o ortamda rengin işi", "seçilen renkleri söyleyen kısa cümle"]},
        "iki_aday": {"ad": "İKİ ADAY: her kararda iki makul aday tartılır, biri gerekçeyle kazanır (ekranda halka önce bir adaya, sonra kazanana gider). Comic Sans ya da saçma yanlış seçim YOK.",
                     "font": ["iki aday yazı tipi olduğunu söyleyen kısa cümle", "ikisini bu sektöre göre tartan cümle", "kazananı söyleyen kısa cümle"],
                     "renk": ["iki renk adayı olduğunu söyleyen kısa cümle", "tartı: hangisi neden", "kazanan renkleri söyleyen kısa cümle"]},
        "esnaf_sesi": {"ad": "ESNAFIN SESİ: kararlar esnafın kendi ağzından bir istekle açılır, tasarımcı bunu ustaca karşılar (esnafı küçümseme). Yanlış seçim gösterisi YOK.",
                       "font": ["esnafın bu sektöre özgü yazı isteği, tırnak içinde", "isteği nasıl karşıladığımız", "kısa sonuç cümlesi"],
                       "renk": ["esnafın renk isteği ya da itirazı, tırnak içinde", "uzlaşma ve gerekçe", "seçilen renkleri söyleyen kısa cümle"]},
    },
    "web": {
        "yanlis_duzelt": {"ad": "YANLIŞ → DOĞRU: kapakta önce yanlış sektörün fotoğrafı (YANLIŞ_FOTO) görünür, espriyle düzeltilir.",
                          "kapak": ["'Önce kapak fotoğrafı.' gibi kısa cümle", "yanlış fotoğraf anı: verilen YANLIŞ_FOTO sektörünün fotoğrafı konuyor; espri sektöre bağlı ('yanlışlıkla X koyduk, usta uyardı' kalıbını tekrar etme)", "doğru, sektöre uygun fotoğrafa geçiş cümlesi"]},
        "neden_bu": {"ad": "GEREKÇE: her bölüm bu sektöre özgü somut bir nedenle anlatılır; izleyici bir şey öğrenir. Yanlış fotoğraf YOK, 'yanlış dosya' YOK.",
                     "kapak": ["kapak kararını açan kısa cümle", "bu sektörde müşterinin kapakta ilk görmek istediği şey ve nedeni", "fotoğrafın yerine oturduğu an"]},
        "musteri_gozu": {"ad": "MÜŞTERİ GÖZÜ: site, telefondan açan müşterinin gözünden anlatılır (ilk saniyede ne arar, neye dokunur). Yanlış fotoğraf YOK.",
                         "kapak": ["müşteri siteyi açıyor gibi kısa an", "ilk saniyede gördüğü ve hissettiği", "kapak yerine oturur"]},
        "iki_aday": {"ad": "İKİ ADAY: kapak ve özellikte iki makul seçenek tartılır, biri gerekçeyle kazanır. Saçma yanlış seçim YOK.",
                     "kapak": ["iki kapak adayı olduğunu söyleyen kısa cümle", "tartı: hangisi neden", "kazananın yerine oturduğu an"]},
        "esnaf_sesi": {"ad": "ESNAFIN SESİ: kararlar esnafın kendi ağzından bir istekle açılır ('Dükkânın önü görünsün'), Siteci Abi ustaca karşılar. Yanlış fotoğraf YOK.",
                       "kapak": ["esnafın kapak isteği, tırnak içinde", "Siteci Abi'nin cevabı", "kapak yerine oturur"]},
    },
}
ACILIS = {
    "sonuc_once": "SONUÇ ÖNCE: bitmiş tasarımın en çarpıcı ayrıntısını ilk cümlede söyle, nasıl yapıldığı sonra gelsin ('Bu kartın köşesi bilerek yuvarlak; sebebi lastikte.').",
    "musteri_cumlesi": "MÜŞTERİ CÜMLESİ: o işletmeye her gün söylenen gerçekçi bir müşteri cümlesiyle, tırnak içinde başla; firmayı hemen bağla.",
    "firma_ani": "FİRMA ANI: firmanın bir anını tek cümleyle sahnele (saat, ses, koku, ışık); firma adı bu cümlede geçsin.",
    "soru": "SORU: izleyiciye bu bölümün tasarım kararıyla ilgili iki seçenekli bir soru sor; cevabı videonun içinde ver.",
    "meydan_okuma": "MEYDAN OKUMA: izleyiciye küçük bir görev ver ('Bu kartta saklı bir ayrıntı var, sonuna kadar bul'); o ayrıntıyı son vuruşlardan birinde mutlaka açıkla.",
    "sektor_gozlemi": "SEKTÖR GÖZLEMİ: o sektörde herkesin bildiği ama kimsenin söylemediği bir gözlemle başla; rakam, istatistik, uydurma bilgi yok.",
    "tersine": "TERSİNE: beklenenin tersini söyleyerek başla ('Dönerciye kırmızı kart yapmayacağız.') ve nedenini bölüm içinde ver.",
}
KAPANIS_VARYANT = {
    "kartvizit": [
        KAPANIS["kartvizit"],
        "Sıradaki kartvizit senin firman olabilir: yorumlara firma adını ve sektörünü yaz, en çok beğeni alan kazanır!",
        "Yarın kimin kartı çıkacak? Yorumlara firma adını ve sektörünü yaz, en çok beğeni alan kazanır!",
        "Esnaf bir dostun varsa bu videoyu ona gönder. Yorumlara firma adını ve sektörünü yazın, en çok beğeni alan kazanır!",
        "Bu kartı kaydet, lazım olur. Seninkini de yapalım: yorumlara firma adını ve sektörünü yaz, en çok beğeni alan kazanır!",
    ],
    "web": [
        KAPANIS["web"],
        "Sıradaki site senin firman olabilir: yorumlara firma adını ve sektörünü yaz, en çok beğeni alan kazanır!",
        "Yarın kimin sitesi açılacak? Yorumlara firma adını ve sektörünü yaz, en çok beğeni alan kazanır!",
        "Sitesi olmayan bir esnaf tanıyorsan bu videoyu ona gönder. Yorumlara firma adı ve sektör, en çok beğeni alan kazanır!",
        "Bu videoyu kaydet, siteni yaptırırken işine yarar. Seninkini de yapalım: yorumlara firma adını ve sektörünü yaz, en çok beğeni alan kazanır!",
    ],
}
# her bölümde aynı geçen ifadeler (canlı espri hafızasından, 2026-12-09); anlatımda yasak
YASAK_TEKRAR = ["kahvemiz", "kahvemizi", "çayımızı", "kollarımızı sıvadık", "yanlış dosya", "bugünün örnek firması", "bugünkü firma",
                "her gün yeni bir firma", "tasarımcımız panikledi"]
YANLIS_AKIS_KELIME = ["comic sans", "yanlışlıkla", "yanlış dosya", "yanlış renk", "yanlış font", "yanlış yazı tipi"]
ACILIS_BUGUN = re.compile(r"^\W*bugün(ün|kü)?\b", re.I)
ESKI_ACIKLAMA = re.compile(r"için .{0,40}(kartvizit|web sitesi) tasarımı\s*[–-]\s*gün", re.I)


def akis_sec(tur: str) -> str:
    """Hikâye akışı: yanlis_duzelt son 3 bölümde yoksa ve şans (%25) tutarsa; diğerleri son 2 bölümde tekrar etmez."""
    son = oku(f"{tur}-son-akis.json", [])
    if "yanlis_duzelt" not in son[-3:] and random.random() < 0.25:
        return "yanlis_duzelt"
    aday = [k for k in AKIS[tur] if k != "yanlis_duzelt" and k not in son[-2:]] or [k for k in AKIS[tur] if k != "yanlis_duzelt"]
    return random.choice(aday)


def acilis_sec(tur: str) -> str:
    son = oku(f"{tur}-son-acilis.json", [])
    return random.choice([k for k in ACILIS if k not in son[-4:]] or list(ACILIS))


def kapanis_sec(tur: str) -> str:
    son = oku(f"{tur}-son-kapanis.json", [])
    return random.choice([k for k in KAPANIS_VARYANT[tur] if k not in son[-2:]] or KAPANIS_VARYANT[tur])


def _ilk_iki(c) -> str:
    return " ".join(re.findall(r"\w+", str(c or "").lower())[:2])


YASAK_KALIP = r"sanıl(ır|ırdı|ır mı)|sanırlar|sanırdı|sanırsınız"  # "X yapsak Y sanılırdı" kalıbı aşırı tekrarlandı


def mizah_sec(tur: str) -> list[str]:
    """Bu bölüm için iki farklı mizah türü: son 2 bölümde kullanılanlar dışından."""
    son = [t for x in oku(f"{tur}-son-mizah.json", [])[-2:] for t in x]
    aday = [k for k in MIZAH if k not in son] or list(MIZAH)
    if len(aday) < 3:
        aday = list(MIZAH)
    if tur == "web" and "mini_sahne" in aday and random.random() < 0.6:  # Siteci Abi: paylaşılan an müşteri-esnaf sahnesi
        return ["mini_sahne"] + random.sample([k for k in aday if k != "mini_sahne"], 2)
    return random.sample(aday, 3)


YASAK_KELIME = ["muhteşem", "inanılmaz", "haydi", "kaçırmayın", "keşfedelim", "kanka", "turaklar", "garanti", "en iyi", "bir numara"]

SEMA = {
    "kartvizit": """{
 "kanca": "1 cümle, verilen AÇILIŞ TİPİNE göre; izleyici ilk duyuşta ne demek istediğini anlar (firmanın gerçek derdi ya da merak sorusu). Neyle kıyaslandığı belirsiz karşılaştırma YOK. 'Bugün…' ile BAŞLAMA; 'Bugünün örnek firması' YASAK.",
 "ekran_kanca": "videonun 0. karesinde dev puntoyla yazılacak 3-6 kelime: kancanın (ilk sesli cümlenin) AYNI mesajı ve kancadaki en az bir kelimeyi AYNEN içerir; izleyicinin derdi, merakı ya da somut faydası; ilk okumada anlaşılır (ör. yorumun kendisi kısaltılmış, '<sektör> için nasıl bir kart?', esnafın gerçek derdi). Neyle kıyaslandığı belirsiz karşılaştırma YOK ('…kartvizitten dayanıklı' gibi). Firma adı tek başına kanca DEĞİL; 'Gün', 'Bugünün firması', selam YOK; uydurma yok",
 "tanitim": "1-2 kısa cümle: firma adı + sektör burada ya da kancada mutlaka geçsin; açılıştaki merakı büyüt.",
 "font": @FONT@,
 "renk": @RENK@,
 "perdah": ["günün perdahını açılış anıyla anlatan cümle", "perdahla sektörü bağlayan sıcak espri"],
 "arka": ["arka yüze ne koyduğumuzu anlatan kısa cümle (Instagram adresi ve karekod)", "kısa tamamlayıcı cümle"],
 "maket": ["'Ve işte, baskıya hazır!' benzeri", "açılış esprisine geri dönen (callback) kısa cümle"],
 "slogan": "kart üstü 2-4 kelimelik, iddiasız sıcak slogan (ör. 'Lezzetin durağı')",
@YANLIS_RENK@
 "dogru_renk": {"ana": "#hex koyu ya da zemin rengi", "vurgu": "#hex canlı vurgu", "yazi": "#hex"},
 "font_stil": "modern | klasik | guclu | samimi",
 "kapak_baslik": "kapak/ilk kare için 2-4 kelime (ör. 'Dönerciye kartvizit')",
 "aciklama": "Instagram açıklaması: ilk satır kancanın merakını taşıyan kısa cümle ('<Firma> için … tasarımı – Gün <n>' kalıbı YASAK), ikinci satır '<Firma> · <sektör> · Gün <n>', sonra 1 kısa cümle; hashtag yok",
 "soru": "yorumda TEK KELİMEYLE cevaplanacak iki seçenekli soru, bu bölümün tasarım kararıyla ilgili (ör. 'Kraft mı parlak mı?', 'Koyu mu açık mı?'); en fazla 6 kelime, soru işaretiyle biter",
 "etiketler": ["en fazla 5 hashtag: 2 tür, 1 sektör, 1 şehir, 1 seri (#yorumdantasarım)"]
}""",
    "web": """{
 "kanca": "1 cümle, verilen AÇILIŞ TİPİNE göre; izleyici ilk duyuşta ne demek istediğini anlar (firmanın gerçek derdi ya da merak sorusu). Neyle kıyaslandığı belirsiz karşılaştırma YOK. 'Bugün…' ile BAŞLAMA; 'Bugünün örnek firması' YASAK.",
 "ekran_kanca": "videonun 0. karesinde dev puntoyla yazılacak 3-6 kelime: kancanın (ilk sesli cümlenin) AYNI mesajı ve kancadaki en az bir kelimeyi AYNEN içerir; izleyicinin derdi, merakı ya da somut faydası; ilk okumada anlaşılır (ör. yorumun kendisi kısaltılmış, '<sektör> için nasıl bir site?', esnafın gerçek derdi). Neyle kıyaslandığı belirsiz karşılaştırma YOK ('…kartvizitten dayanıklı' gibi). Firma adı tek başına kanca DEĞİL; 'Gün', 'Bugünün firması', selam YOK; uydurma yok",
 "tanitim": "1-2 kısa cümle; firma adı + sektör burada ya da kancada mutlaka geçsin; ona yepyeni bir site yaptığımızı söyle (sitesi olmadığını iddia etme).",
 "kapak": @KAPAK@,
 "baslik": ["sitenin başlığını yazarken söylenen kısa cümle"],
 "icerik": ["hizmet/ürün kartlarının dizildiğini anlatan kısa cümle", "sektöre bağlı sıcak espri; esnafın kendini göreceği, arkadaşına göndereceği an"],
 "ozellik": ["günün Site Mucidi özelliğini açılış anıyla anlatan cümle", "özelliği sektöre bağlayan espri"],
 "cihaz": "'Telefonda da hazır, bilgisayarda da!' benzeri",
 "hazir": "'Bu site Site Mucidi'nde satışa hazır bekliyor.' benzeri; callback espri eklenebilir",
 "site_baslik": "sitenin ana başlığı, 3-6 kelime, iddiasız",
 "site_alt": "site alt başlığı, 8-14 kelime, iddiasız",
 "kapak_baslik": "kapak için 2-4 kelime",
 "aciklama": "Instagram açıklaması: ilk satır kancanın merakını taşıyan kısa cümle ('<Firma> için … tasarımı – Gün <n>' kalıbı YASAK), ikinci satır '<Firma> · <sektör> · Gün <n>', sonra 1 kısa cümle; hashtag yok",
 "soru": "yorumda TEK KELİMEYLE cevaplanacak iki seçenekli soru, bu bölümün tasarım kararıyla ilgili (ör. 'Kraft mı parlak mı?', 'Koyu mu açık mı?'); en fazla 6 kelime, soru işaretiyle biter",
 "etiketler": ["en fazla 5 hashtag"]
}""",
}


def sema(tur: str, akis: str) -> str:
    a = AKIS[tur][akis]; js = lambda x: json.dumps(x, ensure_ascii=False)  # noqa: E731
    if tur == "kartvizit":
        yr = (' "yanlis_renk_ad": "esprideki yanlış renk adı (ör. \'pembe-mor\')",\n "yanlis_renk": ["#hex", "#hex"],'
              if akis == "yanlis_duzelt" else "")
        return SEMA[tur].replace("@FONT@", js(a["font"])).replace("@RENK@", js(a["renk"])).replace("@YANLIS_RENK@\n", yr + ("\n" if yr else ""))
    return SEMA[tur].replace("@KAPAK@", js(a["kapak"]))


def kurallar() -> str:
    return (ICERIK / "uzman-kurallari.md").read_text()


def _metinler(tur: str, s: dict) -> list[tuple[str, str]]:
    """Vuruş adı + cümle listesi (anlatım sırası)."""
    sira = ["kanca", "tanitim", "font", "renk", "perdah", "arka", "maket"] if tur == "kartvizit" else \
           ["kanca", "tanitim", "kapak", "baslik", "icerik", "ozellik", "cihaz", "hazir"]
    out = []
    for v in sira:
        d = s.get(v)
        for c in (d if isinstance(d, list) else [d]):
            if c and str(c).strip():
                out.append((v, str(c).strip()))
    out.append(("kapanis", s.get("_kapanis") or KAPANIS[tur]))
    return out


ORNEK_FIRMA_NOTU = ('BU FİRMA YORUMDAN GELMEDİ: vitrin için seçilmiş örnek firma. "yorumlardan geldi", "yorum yazdı", '
                    '"yorumunuz", "yorumdan seçtik" gibi ifadeler KULLANMA. Firmayı doğrudan adıyla an; "Bugünün örnek firması" kalıbını KULLANMA.')
YORUM_IDDIASI = r"yorumlar(?:ımız)?dan (?:bir |gel|seç)|yorumdan (?:gel|seç)|yorum(?:u|unu)? yaz(?:dı|mış)|yorumuyla seç"


# 2026-12-14 (Düzelt Ustası): Siteci 14.12 üç denemede "rakam var" / "kapak en az 2 cümle" / 86 kelime ile taslak kaldı.
# Biçim sorunlarını Gemini'ye bırakmadan kodla onar: rakamları Türkçe yazıya çevir, tek metin gelen çok cümleli alanı listeye böl.
_BIR = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_ON = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]


def sayi_yazi(n: int) -> str:
    if n == 0:
        return "sıfır"
    if n >= 10 ** 12:
        return str(n)
    parca = []
    for deger, ad in ((10 ** 9, "milyar"), (10 ** 6, "milyon"), (1000, "bin")):
        k, n = divmod(n, deger)
        if k:
            parca.append(ad if (k == 1 and deger == 1000) else f"{sayi_yazi(k)} {ad}")
    y, n = divmod(n, 100)
    if y:
        parca.append(("" if y == 1 else _BIR[y] + " ") + "yüz")
    o, b = divmod(n, 10)
    if o:
        parca.append(_ON[o])
    if b:
        parca.append(_BIR[b])
    return " ".join(parca)


def _rakam_yaziya(c: str) -> str:
    c = re.sub(r"%\s*(\d+)", lambda m: "yüzde " + m.group(1), c)
    c = re.sub(r"(\d)\.(\d{3})(?!\d)", r"\1\2", c)          # 1.000 → 1000
    return re.sub(r"\d+", lambda m: sayi_yazi(int(m.group())), c)


def onar(tur: str, s: dict) -> dict:
    for v in (["font", "renk", "perdah", "arka", "maket"] if tur == "kartvizit" else ["kapak", "icerik", "ozellik"]):
        d = s.get(v)
        if isinstance(d, list) and len(d) == 1 and isinstance(d[0], str):   # 2026-12-19: tek öğeli listede çok cümle
            d = d[0]
        if isinstance(d, str):
            parca = [x.strip() for x in re.split(r"(?<=[.!?…])\s+", d) if x.strip()]
            s[v] = parca if len(parca) >= 2 else [d]
    for v in ["kanca", "tanitim", "kapak", "baslik", "icerik", "ozellik", "cihaz", "hazir",
              "font", "renk", "perdah", "arka", "maket"]:
        d = s.get(v)
        if isinstance(d, str):
            s[v] = _rakam_yaziya(d)
        elif isinstance(d, list):
            s[v] = [_rakam_yaziya(x) if isinstance(x, str) else x for x in d]
    return s


def denetle(tur: str, s: dict, firma: dict | None = None) -> list[str]:
    sorun = []
    if firma is not None and firma.get("kaynak") != "yorum":   # P0 2026-12-01: örnek firma yorumdan gelmiş gibi sunulamaz
        tum = " ".join(str(v) for k_, v in s.items() if not k_.startswith("_") and k_ not in ("etiketler", "soru") and isinstance(v, (str, list)))
        if re.search(YORUM_IDDIASI, tum.lower()):
            sorun.append("örnek firma yorumdan gelmiş gibi anlatılmış ('yorumlardan geldi' vb. YASAK; firmayı doğrudan adıyla an)")
    metin = " ".join(c for _, c in _metinler(tur, s))
    kp = s.get("_kapanis") or KAPANIS[tur]
    kelime = len(metin.split()) - len(kp.split())
    if not 55 <= kelime <= 85:
        sorun.append(f"anlatım {kelime} kelime (55-85 olmalı)")
    for y in YASAK_KELIME:
        if y in metin.lower():
            sorun.append(f"yasak kelime: {y}")
    govde = metin.replace(kp, "").lower()
    if re.search(r"\d", govde):
        sorun.append("rakam var (sayılar yazıyla)")
    if re.search(YASAK_KALIP, metin.lower()):
        sorun.append("'X değil Y sanılırdı' kalıbı yasak (son bölümlerde aşırı tekrarlandı); başka espri mekanizması kullan")
    sorun += strateji.acilis_sorunu(s.get("kanca"), s.get("tanitim"))
    # 2026-12-24 açılış standardı (kullanıcı: "Pakete giren kâğıt kartvizitten dayanıklı" anlamca tuhaf, merak açmıyor)
    if acilis.kiyas_var(s.get("kanca")) or acilis.kiyas_var(s.get("ekran_kanca")):
        sorun.append("kanca/ekran_kanca neyle kıyaslandığı belirsiz bir karşılaştırma ('…kartvizitten dayanıklı'): anlamsız karşılaştırma yok; "
                     "firmanın gerçek derdi, yorumun kendisi ya da '<sektör> için nasıl bir " + ("kart" if tur == "kartvizit" else "site") + "?' türü anlaşılır merak yaz")
    ek_k = acilis._duz(s.get("ekran_kanca"))
    if ek_k and (len(ek_k.split()) > acilis.ACILIS_KELIME_SINIR or not acilis._kelime(ek_k) & acilis._kelime(s.get("kanca"))):
        sorun.append("ekran_kanca 3-6 kelime olmalı ve kancadaki en az bir kelimeyi AYNEN içermeli (ekran yazısı ile ilk sesli cümle aynı mesaj)")
    # 2026-12-09 çeşitlilik denetimi
    if ACILIS_BUGUN.search(str(s.get("kanca") or "")):
        sorun.append("kanca 'Bugün…' ile başlıyor (her bölüm böyle açılıyordu); verilen açılış tipine göre başka bir cümleyle başla")
    for y in YASAK_TEKRAR:
        if y in govde:
            sorun.append(f"tekrar eden kalıp: '{y}' (son bölümlerde hep kullanıldı, başka bir şey yaz)")
    if s.get("_akis") and s["_akis"] != "yanlis_duzelt":
        for y in YANLIS_AKIS_KELIME:
            if y in govde:
                sorun.append(f"bu bölümün akışı '{s['_akis']}': yanlış seçim esprisi yok ('{y}' geçmemeli)"); break
    ik = _ilk_iki(s.get("kanca"))
    if ik and any(_ilk_iki(x) == ik for x in oku(f"{tur}-son-kancalar.json", [])[-4:]):
        sorun.append(f"kanca son bölümlerden biriyle aynı iki kelimeyle başlıyor ('{ik}'); farklı başla")
    if firma and firma.get("firma"):
        # 2026-12-12 (Düzelt Ustası): Türkçe büyük/küçük ve boşluk farkı ("MCHTTASARIM", "Mcht Tasarım") eşleşmiyordu → 11.12 taslak
        def _sade(x: str) -> str:
            x = str(x).replace("I", "ı").replace("İ", "i").lower().translate(str.maketrans("ıçğöşü", "icgosu"))
            return re.sub(r"\W+", "", x)
        ad = next((w for w in re.findall(r"\w+", firma["firma"].lower()) if len(w) >= 3), "")
        if ad and _sade(ad) not in _sade(str(s.get("kanca") or "") + " " + str(s.get("tanitim") or "")):
            sorun.append("firma adı kancada ya da tanıtımda geçmiyor")
    if metin.count("!") > 7:
        sorun.append("çok ünlem")
    for v in (["font", "renk", "perdah", "arka", "maket"] if tur == "kartvizit" else ["kapak", "icerik", "ozellik"]):
        if not isinstance(s.get(v), list) or len(s[v]) < 2:
            sorun.append(f"{v} en az 2 cümle olmalı")
    for v, c in _metinler(tur, s):
        if v != "kapanis" and len(c.split()) > 16:
            sorun.append(f"uzun cümle: {c[:40]}…")
    return sorun


def yaz(tur: str, firma: dict, gun: int, yildiz: dict, yanlis_foto: str = "") -> dict:
    ornek = oku(f"{tur}-son-espriler.json", [])[-8:]
    mz = mizah_sec(tur)
    akis, acilis, kapanis = akis_sec(tur), acilis_sec(tur), kapanis_sec(tur)
    istem = f"""Tür: {'kartvizit' if tur == 'kartvizit' else 'web sitesi'} bölümü, Gün {gun}.
Firma: {firma['firma']} · Sektör: {firma['sektor']} · Şehir: {firma.get('sehir') or '-'}
{('HESAP SAHİBİNİN İSTEĞİ (öncelikli; bölümü bu isteğe göre kur, tema/özel gün/espri isteğini uygula): ' + firma['istek']) if firma.get('istek') else ('Seçilen yorum (@' + (firma.get('kullanici') or '-') + ', ' + str(firma.get('begeni', 0)) + ' beğeni): "' + firma.get('yorum', '') + '"' if firma.get('kaynak') == 'yorum' else ORNEK_FIRMA_NOTU)}
Günün yıldızı: {yildiz['ad']} — açılış anı: {yildiz['acilis']}
{('YANLIŞ_FOTO (espri için yanlışlıkla konan fotoğrafın sektörü): ' + yanlis_foto) if (yanlis_foto and akis == 'yanlis_duzelt') else ''}
BU BÖLÜMÜN AÇILIŞ TİPİ: {ACILIS[acilis]}
BU BÖLÜMÜN HİKÂYE AKIŞI: {AKIS[tur][akis]['ad']}
ESPRİ: üç-dört espri yeter; akışa hizmet etsin, sona açılışa geri dönen (callback) bir cümle koy. Tasarımcının kendine takılması (kahve, panik, çay) YOK.
KAPANIŞ (anlatıma EKLEME, kod ekler): "{kapanis}"
BU BÖLÜMÜN MİZAH TÜRLERİ (sınır değil; esprileri bu türlere dağıt, art arda iki espri aynı mekanizma olmasın):
1. {MIZAH[mz[0]]}
2. {MIZAH[mz[1]]}
3. {MIZAH[mz[2]]}
{firma.get('_radar') or ''}
Son bölümlerde kullanılan espriler (konusu da kalıbı da tekrar etmesin): {json.dumps(ornek, ensure_ascii=False)}
{strateji.istem_eki(oku(f"{tur}-son-kancalar.json", []))}Şu JSON şemasını doldur (yalnız JSON):
{strateji.sema_ekle(sema(tur, akis))}"""
    kim = "Sen Siteci Abi'sin: sıcak, esprili, esnaf dostu bir Türk web tasarımcısı-anlatıcı." if tur == "web" else "Sen sıcak, esprili bir Türk tasarımcı-anlatıcısın."
    sistem = kim + " Kısa Reels anlatımı yazarsın. Aşağıdaki kurallara harfiyen uy.\n\n" + kurallar()
    # 2026-12-03 (Düzelt Ustası): Siteci 02.12 son deneme 108 → 93 kelimeyle iki kez denetime takılıp taslak kaldı → 3 deneme
    # ve uzunluk sorununda açık kelime hedefi.
    # 2026-12-19 (Düzelt Ustası): Siteci 18.12 üç denemede 89/100/99 kelime → her yeniden deneme 0.95 sıcaklıkta SIFIRDAN
    # yazıldığı için yine uzun (ya da başka sorunlu) geliyordu → taslak. Artık yeniden denemede önceki taslak verilir ve
    # yalnız sorunlu yerleri düzeltmesi istenir (düşük sıcaklık); uzunlukta kaç kelime çıkarılacağı açıkça söylenir.
    onceki = None
    for deneme in range(4):   # 2026-12-14: 3 → 4 (biçim onarımı sonrası kalan içerik sorunları için)
        ek, sicaklik = "", 0.95
        if deneme:
            ek = f"\nÖnceki denemede sorunlar vardı, düzelt: {sorunlar}"
            m = next((re.search(r"anlatım (\d+) kelime", x) for x in sorunlar if "kelime (55-85" in x), None)
            if m:
                k = int(m.group(1))
                ek += ("\nUZUNLUK: kapanış hariç tüm anlatım TOPLAM 65-75 kelime olsun; " +
                       (f"şu an {k} kelime, en az {k - 75} kelime ÇIKAR: cümleleri kısalt/birleştir, gerekirse bir espriyi çıkar."
                        if k > 85 else f"şu an {k} kelime, {65 - k} kelime kadar EKLE."))
            if onceki:
                ek += ("\n\nÖNCEKİ TASLAK (baştan yazma; aynı firma, akış ve esprilerle YALNIZ yukarıdaki sorunları düzelt, "
                       "alanları ve şemayı koru, yalnız JSON döndür):\n" + json.dumps(onceki, ensure_ascii=False))
                sicaklik = 0.5
        try:
            s = json_sor(sistem, istem + ek, sicaklik)
        except Exception as e:  # noqa: BLE001
            gunluk(f"senaryo yazılamadı: {e}"); break
        if not isinstance(s, dict):
            sorunlar = ["JSON nesnesi değil"]; continue
        s["_akis"], s["_acilis"], s["_kapanis"] = akis, acilis, kapanis
        onar(tur, s)
        sorunlar = denetle(tur, s, firma)
        onceki = {k_: v for k_, v in s.items() if not k_.startswith("_")}
        if not sorunlar:
            s["_kaynak"] = "gemini"; s["_mizah"] = mz
            ilk = str(s.get("aciklama") or "").split("\n", 1)
            if ESKI_ACIKLAMA.search(ilk[0]) and s.get("kanca"):   # eski kalıp geldiyse kanca başa, kalıp ikinci satıra
                s["aciklama"] = str(s["kanca"]).strip() + "\n" + "\n".join(ilk)
            return s
        gunluk(f"senaryo denetimi: {sorunlar}")
    gunluk("yedek senaryo kullanılıyor")
    return yedek(tur, firma, gun, yildiz, yanlis_foto)


def yedek(tur: str, firma: dict, gun: int, yildiz: dict, yanlis_foto: str = "") -> dict:
    f, sk = firma["firma"], firma["sektor"].lower()
    yorumdan = firma.get("kaynak") == "yorum"
    kanca = f"Bugün yorumlardan bir {sk} geldi: {f}!" if yorumdan else f"Bugünün örnek firması bir {sk}: {f}!"
    kim = "Yorumlardan gelen firmaya" if yorumdan else "Bugünün örnek firmasına"
    if tur == "kartvizit":
        return {"_kaynak": "yedek", "kanca": kanca, "tanitim": "Kollarımızı sıvadık, kahvemizi koyduk. Başlıyoruz.",
                "font": ["Önce yazı tipi.", "Comic Sans mı? Yok, o kadar da rahat değiliz.", "Net, okunaklı, güven veren bir yazı tipi."],
                "renk": ["Renk...", "Pembe-mor mu? Bu kartvizit değil, doğum günü balonu olur.", "Sektöre yakışan, sıcak ve sade renkler."],
                "perdah": [f"Bugünün sürprizi: {yildiz['ad']}.", "Elinize alınca fark edeceksiniz, söz."],
                "arka": ["Arkasına Instagram adresi ve bir karekod.", "Okutan direkt sizi bulur."],
                "maket": ["Ve işte, baskıya hazır!", "Kahvemiz soğudu ama kart sıcacık oldu."],
                "slogan": "Güvenin adresi", "yanlis_renk_ad": "pembe-mor", "yanlis_renk": ["#ff4fd8", "#8a2be2"],
                "dogru_renk": {"ana": "#14161c", "vurgu": "#d0021b", "yazi": "#ffffff"}, "font_stil": "modern",
                "kapak_baslik": f"{firma['sektor']} kartviziti", "aciklama": f"{f} için {yildiz['ad']} kartvizit tasarımı – Gün {gun}\n{kim} kartvizit tasarladık.",
                "etiketler": ["#kartvizit", "#kartvizittasarımı", "#" + re.sub(r"\W", "", sk), "#sakarya", "#yorumdantasarım"]}
    return {"_kaynak": "yedek", "kanca": kanca, "tanitim": "Ama bir sorun var: web sitesi yok. Hemen başlıyoruz.",
            "kapak": ["Önce kapak fotoğrafı.", f"Bu ne? Bir {yanlis_foto or 'başka sektör'} fotoğrafı mı? Yanlış dosya!", "İşte, tam sektöre uygun bir kapak."],
            "baslik": ["Başlığı yazıyoruz."], "icerik": ["Hizmetler tek tek diziliyor.", "Müşteri ne arıyorsa ilk bakışta görsün."],
            "ozellik": [f"Bugünün özelliği: {yildiz['ad']}.", "Tek dokunuşla iş tamam."], "cihaz": "Telefonda da hazır, bilgisayarda da!",
            "hazir": "Bu site, Site Mucidi'nde satışa hazır bekliyor.", "site_baslik": f"{f}", "site_alt": f"{firma.get('sehir') or 'Sakarya'}'da güvenilir {sk} hizmeti; bize ulaşın, yardımcı olalım.",
            "kapak_baslik": f"{firma['sektor']} sitesi", "aciklama": f"{f} için {yildiz['ad']} web sitesi tasarımı – Gün {gun}\n{kim} web sitesi yaptık.",
            "etiketler": ["#websitesi", "#webtasarım", "#" + re.sub(r"\W", "", sk), "#sakarya", "#yorumdantasarım"]}


def yildiz_sec(tur: str, sektor_anahtar: str) -> dict:
    """Günün perdahı/özelliği: son 7 bölümde kullanılanı seçme; sektöre uygun olana öncelik."""
    liste = json.loads((ICERIK / ("perdahlar.json" if tur == "kartvizit" else "site-ozellikleri.json")).read_text())
    son = [b.get("yildiz") for b in oku(f"{tur}-bolumler.json", [])[-7:]]
    adaylar = [x for x in liste if x["kod"] not in son] or liste
    uygun = [x for x in adaylar if sektor_anahtar in x.get("uygun", [])]
    return random.choice(uygun or adaylar)


def anlatim(tur: str, s: dict) -> list[tuple[str, str]]:
    return _metinler(tur, s)
