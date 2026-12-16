# Kiem chung code Gemini crop_cells + train_pilot

Ngay 15/12/2026. Muse chay lai logic hai file Gemini tren VM
(71 frame gop tu ranklux/rankmiss/cafe/jhin/extra, venv sklearn 1.10.0).

## crop_cells
- 24 frame ok, 216 o cat, 0 frame thieu, 22 dong position_uncertain,
  11 dong skip_unverified.
- Doi chieu file nhan exact 26 frame: 22 frame khop hoan toan 9 o,
  0 frame lech o. Gemini bo sot 4 frame exact (cafe 09m00, cafe 10m00,
  cafe 20m00, jhin 02m00) va lay them 2 frame Rell ranklux 17m00/19m00
  theo marker u1= (vi tri cot 1 chua doi chieu exact).
- Phan bo: EMPTY 154/216, Annie 7, Kayn 7, Neeko 6, Lux 5, Senna 5,
  Shyvana 4, con lai <=3.
- Overlay luoi 16:10 tren frame cafe 16:9: diem nam o chan tuong,
  lech trai khoang 30px va thap hon tam than khoang 40px o 1920x1080.
  Crop 106x97px quanh chan van chua phan lon tuong nhung cat dau/
  thanh mau. Can dich tam crop len tren truoc khi train nghiem tuc.

## train_pilot
- 7 lop >=4 mau: Annie, EMPTY, Kayn, Lux, Neeko, Senna, Shyvana.
- Train 140 mau/18 frame, test 48 mau/6 frame, chia theo frame dung.
- Accuracy test 97.92% (47/48), baseline doan EMPTY 89.58% (43/48).
- Canh bao: test co 43 o EMPTY va chi 5 o tuong, dung 4/5 o tuong.
  Con so 97.92% chu yeu do lop EMPTY, khong chung minh nhan dien
  tuong tot. Loi duy nhat Annie -> EMPTY.
- Suy luan 0.20 ms/o tren VM.

## Ket luan
Code Gemini dung duoc lam pilot, khong dot ngan sach Claude.
Chua ap thang vao laptop lam ban chuan vi: (1) dung labels_board +
doan vi tri tu note thay vi file exact, (2) tam crop lech chan tuong,
(3) accuracy bi lop EMPTY chi phoi, can bao rieng o tuong.
Buoc tiep: sua crop dung file exact + dich tam len, train lai bao
accuracy rieng EMPTY va tuong, roi moi giao Claude chay tren laptop.
