# Đối chiếu sửa sau khi ghi với OpenStreetMap

**Quyết định ngày 27-11-2026.** Dừng mở bài dài theo lập luận rằng hệ thống hiện có chỉ biết hoàn tác nguyên commit hoặc đánh mất giá trị được xác nhận lại. Công cụ OpenStreetMap đã sửa có chọn lọc và đã dùng xác nhận ở phạm vi đối tượng để giữ nguyên dữ liệu. Phép thử Git trước đó chưa cho thấy tiết kiệm tổng chi phí so với dựng lại từ lịch sử. Hai kết quả này chưa thiết lập một đóng góp mới về cơ chế. [Phép thử Git](2026-11-27_post_commit_repair_pilot.md) · [Mã sửa của OpenStreetMap](https://github.com/openstreetmap/openstreetmap-license-change/blob/73c77a6394bd22442b67cc1d49819f11f451914f/change_bot.rb)

## Một ca vận hành kiểm tra được

Năm 2012, OpenStreetMap phải xử lý những đóng góp cũ không đủ điều kiện cho lần phát hành dữ liệu theo ODbL. Với đối tượng `node/122844242`, người đóng góp đã đặt tọa độ gốc ở v1. Theo giải thích của người tham gia dự án, một người chưa đồng ý điều khoản mới dời điểm ở v2–v3, rồi một bot dọn thẻ cũ ở v4. Bot đổi giấy phép đưa điểm về vị trí gốc ở v5. [Thông báo hoàn thành của dự án](https://blog.openstreetmap.org/2012/07/26/automated-redactions-complete/) · [Giải thích lịch sử đương thời](https://help.openstreetmap.org/questions/16592/user-accepted-new-license-but-their-data-still-got-redacted/)

Đọc API công khai ngày 27-11-2026 cho thấy các phiên bản 1, 5, 6 và 7. V5 là bản sửa của OSMF Redaction Account ngày 19-07-2012 trong changeset `12304314`. So v1 với v5 cho thấy tọa độ trùng khớp, bốn khóa `source`, `tiger:county`, `tiger:tlid`, `tiger:upload_uuid` biến mất, và các thẻ còn lại giữ nguyên. Lịch sử công khai xác nhận kết quả sửa và việc dọn thẻ vẫn được giữ trong bản phân phối. Diễn giải về người đã dời điểm và lần dọn thẻ dựa vào giải thích đương thời, vì API hiện thiếu nội dung v2–v4. Ca này xác nhận nhu cầu ngoài repo và một lần công cụ gốc đã xử lý, đồng thời giới hạn khả năng chạy lại từng thao tác từ API. [Lịch sử XML công khai](https://api.openstreetmap.org/api/0.6/node/122844242/history) · [Changeset của bot](https://www.openstreetmap.org/changeset/12304314) · [Quy tắc API khi có redaction](https://wiki.openstreetmap.org/wiki/Open_Database_License/Changes_in_the_API)

## Chạy mã và kiểm thử gốc

Chạy `ruby test.rb` ở commit `73c77a6394bd22442b67cc1d49819f11f451914f` trên Ruby 2.6.10, Minitest 5.11.3 cùng `algorithms` 1.0.1 và `text` 1.3.1. Các ca dùng cơ sở dữ liệu giả lập của repo upstream và chấm danh sách hành động do bot đề xuất. Bản checkout hiện có được dùng làm đối chứng lịch sử thuật toán, chưa xác minh hash của bản từng chạy trong đợt triển khai năm 2012. [Kho mã tại commit đã chạy](https://github.com/openstreetmap/openstreetmap-license-change/tree/73c77a6394bd22442b67cc1d49819f11f451914f)

Toàn bộ suite chạy **304 test, 7.859 assertions và 2 test thất bại**. Hai lỗi lặp lại khi chạy riêng ở seed khác, một về đổi tên đường và một về thứ tự nút khi đảo chiều đường. Sáu test liên quan trực tiếp bên dưới chạy riêng và đều đạt, với **26 assertions**. Chúng dùng nhãn do dự án OpenStreetMap viết. Các lỗi ngoài sáu test được giữ trong kết quả tổng và chưa được xác định nguyên nhân. [Ca đổi tên đường](https://github.com/openstreetmap/openstreetmap-license-change/blob/73c77a6394bd22442b67cc1d49819f11f451914f/test_needs_clarity.rb#L38) · [Ca đảo chiều đường](https://github.com/openstreetmap/openstreetmap-license-change/blob/73c77a6394bd22442b67cc1d49819f11f451914f/test_way.rb#L211)

| Ca do OpenStreetMap viết | Kết quả mã gốc |
| --- | --- |
| `test_simple_node_clean_edited_unclean_later_then_clean_again` | Hoàn nguyên thẻ bị sửa từ nguồn không đủ điều kiện và giữ thẻ độc lập được thêm vào sau. |
| `test_node_odbl_clean` | Với xác nhận `odbl=clean`, giữ giá trị hiện tại và đề xuất redaction cho phiên bản không đủ điều kiện trước đó. |
| `test_trivial_name_change_by_agreer` | Bỏ tên sau chỉnh sửa nhỏ của người đã đồng ý nếu tên vẫn phụ thuộc đóng góp không đủ điều kiện. Tất cả bảy cặp tên trong test đều đạt. |
| `test_significant_name_change_by_decliner` | Giữ tên thay thế nếu quy tắc của bot xem thay đổi là đáng kể. Cả bốn cặp tên đều đạt. Tên test có chữ `decliner`, còn fixture đánh dấu người ghi tên thay thế là đã đồng ý. |
| `test_node_tags_cleaned_but_then_reverted_to_tainted` | Gỡ giá trị không đủ điều kiện khi giá trị đó xuất hiện lại trong một phiên bản do người đã đồng ý sửa. |
| `test_node_tags_removed_by_decliner` | Giữ kết quả xóa thẻ của người chưa đồng ý theo chính sách cho phép các thao tác xóa kiểu này. |

[Nhãn của ca node](https://github.com/openstreetmap/openstreetmap-license-change/blob/73c77a6394bd22442b67cc1d49819f11f451914f/test_node.rb#L157) · [Nhãn của ca tên](https://github.com/openstreetmap/openstreetmap-license-change/blob/73c77a6394bd22442b67cc1d49819f11f451914f/test_tags.rb#L23) · [Nhãn của ca xác nhận](https://github.com/openstreetmap/openstreetmap-license-change/blob/73c77a6394bd22442b67cc1d49819f11f451914f/test_odbl_tag.rb#L24)

### Kiểm tra cặp có cùng giá trị

Lấy `test_node_odbl_clean` làm mẫu. V1 do người đã đồng ý tạo, v2 có `foo=bar` từ người chưa đồng ý, v3 do người đã đồng ý ghi với cùng `foo=bar`. Chạy mã gốc trên hai lịch sử chỉ khác có hay không có `odbl=clean` ở v3. Kết quả là các hành động được trả về ngoại tuyến. Bảng bỏ khóa đánh dấu khỏi cột dữ liệu để so đúng giá trị `foo`.

| Bằng chứng ở v3 | Dữ liệu sau khi áp dụng hành động | Hành động của bot |
| --- | --- | --- |
| Cùng giá trị, thiếu `odbl=clean` | Bỏ `foo` | Sửa bản hiện tại, yêu cầu redaction v2 và v3 |
| Cùng giá trị, có `odbl=clean` | Giữ `foo=bar` | Giữ nguyên bản hiện tại, yêu cầu redaction v2 |

Thay đổi quyết định đến từ dấu xác nhận. Hướng dẫn của OpenStreetMap yêu cầu người gắn thẻ có căn cứ. Mã bot coi thẻ là xác nhận thủ công về đối tượng, với quy tắc riêng nếu thẻ bị gỡ ở phiên bản sau. Phép thử kiểm tra cách công cụ xử lý dấu này, còn nguồn độc lập ngoài thực địa của `foo` là giả định của fixture. [Quy tắc dùng `odbl=clean`](https://wiki.openstreetmap.org/wiki/Remapping/License_Change_View_on_OSM_Inspector#Per-object_Overrides_with_odbl=clean) · [Cách bot áp dụng dấu xác nhận](https://github.com/openstreetmap/openstreetmap-license-change/blob/73c77a6394bd22442b67cc1d49819f11f451914f/change_bot.rb#L111)

## Giới hạn và quyết định

OpenStreetMap quyết định điều kiện cho giấy phép mới, còn phép thử Git dùng quy tắc nguồn theo từng lần ghi, với giao dịch xuất bản cục bộ. Mã OpenStreetMap cũng có cơ chế chọn trước đối tượng ứng viên. So sánh luận điểm về năng lực có thể dựa vào sáu ca gốc và cặp có dấu xác nhận. So sánh chi phí sẽ cần cùng quy tắc, đầu vào, kết quả và chi phí chuẩn bị dữ liệu. Báo cáo này chưa đo các chi phí đó và chưa chứng minh đối chứng yếu hơn ở các ca hướng tới agent. Chỉ mở lại nhánh bài dài nếu tìm được một workflow có nhu cầu xác minh theo trường mà cách xác nhận hiện tại gây mất phần hợp lệ đo được, hoặc nếu đo được lợi ích tổng chi phí trước một đối chứng cùng chính sách. [Bộ chọn đối tượng của OpenStreetMap](https://github.com/openstreetmap/openstreetmap-license-change/blob/73c77a6394bd22442b67cc1d49819f11f451914f/run_candidates.rb#L7)

## Chạy lại

Lấy repo upstream tại hash trên. Từ thư mục repo đó, với hai gem đã nêu trên và `minitest` trong `GEM_PATH`, chạy:

```sh
ruby test.rb --seed 1729
ruby test.rb --seed 1729 --name '/^test_(simple_node_clean_edited_unclean_later_then_clean_again|node_odbl_clean|trivial_name_change_by_agreer|significant_name_change_by_decliner|node_tags_cleaned_but_then_reverted_to_tainted|node_tags_removed_by_decliner)$/'
ruby test.rb --seed 2731 --name '/way_(name_swap|reversed_by_decliner)$/'
```

Kiểm tra cặp trên bằng cùng bản checkout:

```sh
ruby - <<'RUBY'
require './change_bot'
require './changeset'
require './user'
require 'json'

db = DB.new(changesets: {
  1 => Changeset[User[true]],
  2 => Changeset[User[true]],
  3 => Changeset[User[false]]
})

result = [false, true].map do |marked|
  tags = { "foo" => "bar" }
  tags["odbl"] = "clean" if marked
  history = [
    OSM::Node[[0, 0], { id: 1, changeset: 1, version: 1 }],
    OSM::Node[[0, 0], { id: 1, changeset: 3, version: 2, "foo" => "bar" }],
    OSM::Node[[0, 0], tags.merge(id: 1, changeset: 2, version: 3)]
  ]
  actions = ChangeBot.new(db).action_for(history)
  raise "unexpected deletion" if actions.any? { |action| action.is_a?(Delete) }

  edit = actions.find { |action| action.is_a?(Edit) }
  final = edit ? edit.obj : history.last
  expected_tags = marked ? { "foo" => "bar" } : {}
  published_tags = final.tags.reject { |key, _| key == "odbl" }
  raise "unexpected final data" unless published_tags == expected_tags

  { marker: marked, before: history.last.tags.reject { |key, _| key == "odbl" },
    after: published_tags, edit: !edit.nil?,
    redactions: actions.grep(Redact).map { |action| [action.version, action.mode] } }
end
puts JSON.pretty_generate(result)
RUBY
```
