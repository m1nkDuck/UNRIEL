# Đèn dẫn lối

Bản chơi thử khám phá HD-2D lấy cảm hứng từ dân gian Việt. Từ làng đầu nguồn, người chơi có thể băng qua ruộng bậc thang hoặc men bìa rừng đến miếu đá. Trò chuyện với người giữ đèn và mang viên đá phát sáng về để thắp lại đèn làng.

## Mở dự án lần đầu

1. Cài **Unreal Engine 5.8 trở lên** bằng Epic Games Launcher. Dự án dùng công cụ tạo đồ thị Blueprint của Editor. [Hướng dẫn của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/install-unreal-engine)
2. Mở PowerShell tại thư mục dự án và chạy lệnh dưới đây. Lệnh tạo `.uasset` và `.umap` trong `Content/Exploration`, sau đó mở bản đồ trong Editor.

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\Build-DenDanLoi.ps1 -OpenEditor
   ```

3. Nếu Unreal nằm ở thư mục riêng, truyền thêm `-UnrealEditor 'đường-dẫn-đầy-đủ-tới-UnrealEditor.exe'`.
4. Nhấn **Play**. **WASD** di chuyển theo màn hình và **E** tương tác khi hiện lời nhắc.

## Tạo bản Windows

```powershell
powershell -ExecutionPolicy Bypass -File .\Build-DenDanLoi.ps1 -Package
```

Mở `Builds/Windows/DenDanLoi.exe` sau khi script báo thành công. Giữ nguyên thư mục bản dựng khi chuyển sang máy khác. Nếu có lỗi, xem `Saved/DenDanLoiBuild.json` và `Saved/Logs/DenDanLoi.log`.

## Sửa trong Unreal Editor

- Mở `Exploration/Maps/LangDauNguon` để sửa địa hình, đường đi, nhà, miếu và ánh sáng.
- `BP_Hiker` điều khiển nhân vật, camera và Flipbook. `BP_ExpeditionHUD` chứa lời thoại, mục tiêu và đồ thị nhiệm vụ.
- `Assets/Sprites/Characters.png` là atlas nhân vật gốc cho Paper 2D. Hình và chuyển động được tạo bằng PixelLab, sau đó căn điểm đặt chân và kiểm tra từng hướng. Hướng nam dùng sáu khung đi bộ sau khi bỏ hai khung quay sai hướng. `Tools/prepare_sprites.py` tái tạo atlas bằng Pillow nếu cần sửa các khung nguồn.

## Kiểm tra trong bản dựng

1. Đi qua ruộng và về bằng đường ven rừng. Kiểm tra va chạm, điểm nhìn và lời nhắc tương tác.
2. Nói chuyện với người giữ đèn, lấy đá rồi quay về thắp đèn. Nhấn **E** thêm lần nữa và kiểm tra trạng thái giữ nguyên.
3. Mở phiên mới, lấy đá trước khi gặp người giữ đèn rồi về làng. Kiểm tra đèn sáng và nhiệm vụ hoàn tất. Lặp lại một lượt trong bản Windows Development.
