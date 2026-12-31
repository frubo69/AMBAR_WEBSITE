import Foundation
import Testing
@testable import STAR

struct JSONTests {
    @Test func `туда и обратно — без потерь`() throws {
        let text = #"{"a":[1,2.5,true,null,"ё\n/"],"b":{"c":false}}"#
        let value = try JSON(parsing: text)
        #expect(value.text == text)
        #expect(value["a"].array?.count == 5)
        #expect(value["b"]["c"] == false)
        #expect(value["нет"]["совсем"].isNull)
    }

    @Test func `единица — не «да», но истина`() throws {
        let value = try JSON(parsing: #"{"on":1,"off":0,"yes":true}"#)
        #expect(value["on"] == 1)
        #expect(value["on"] != true)
        #expect(value["on"].isTrue && value["yes"].isTrue && !value["off"].isTrue && !value["нет"].isTrue)
        #expect(value["on"].int == 1)
    }

    @Test func `из сообщения страницы`() {
        let body: [String: Any] = ["op": "torch", "level": NSNumber(value: 0.5), "on": NSNumber(value: true), "x": NSNull()]
        #expect(JSON(foundation: body) == ["op": "torch", "level": 0.5, "on": true, "x": nil])
    }
}
