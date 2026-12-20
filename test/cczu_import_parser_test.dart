import 'package:cczu_campus/data/cczu_schedule.dart';
import 'package:cczu_campus/data/cczu_schedule_parser.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('parses a weekday grid with W/X room fields and a teacher label', () {
    const html = '''
      <table>
        <tr><th>节次</th><th>星期一</th><th>星期二</th><th>星期三</th>
        <th>星期四</th><th>星期五</th><th>星期六</th><th>星期日</th></tr>
        <tr><td>第1-2节</td>
          <td>高等数学<br>教师：张老师<br>X立德楼409<br>1-16周</td>
          <td></td><td></td><td></td><td></td><td></td><td></td></tr>
      </table>
    ''';
    final result = CczuScheduleParser.parseDocuments([html]);
    expect(result.courses, hasLength(1));
    final c = result.courses.single;
    expect(c.name, '高等数学');
    expect(c.teacher, '张老师');
    expect(c.room, 'X立德楼409');
    expect(c.day, 1);
    expect(c.start, 1);
    expect(c.end, 2);
    expect(c.weeks, List.generate(16, (i) => i + 1));
  });

  test('keeps a W/X room that appears after the weeks token', () {
    const html = '''
      <table>
        <tr><th>节次</th><th>星期一</th><th>星期二</th><th>星期三</th>
        <th>星期四</th><th>星期五</th><th>星期六</th><th>星期日</th></tr>
        <tr><td>第3-4节</td>
          <td>大学物理<br>1-16周<br>W1201</td>
          <td></td><td></td><td></td><td></td><td></td><td></td></tr>
      </table>
    ''';
    final c = CczuScheduleParser.parseDocuments([html]).courses.single;
    expect(c.room, 'W1201');
    expect(c.day, 1);
    expect(c.start, 3);
    expect(c.end, 4);
  });

  test('parses the course-list table, including odd/even week ranges', () {
    const html = '''
      <table>
        <tr><th>课程名称</th><th>星期</th><th>节次</th><th>周次</th><th>教室</th><th>教师</th></tr>
        <tr><td>大学英语</td><td>星期三</td><td>3-4</td>
          <td>1-8,10-16</td><td>W1201</td><td>李老师</td></tr>
        <tr><td>体育</td><td>星期五</td><td>5-6</td>
          <td>1-16周（单）</td><td>X操场</td><td></td></tr>
      </table>
    ''';
    final result = CczuScheduleParser.parseDocuments([html]);
    expect(result.courses, hasLength(2));
    final english = result.courses.firstWhere((c) => c.name == '大学英语');
    expect(english.day, 3);
    expect(english.start, 3);
    expect(english.end, 4);
    expect(english.weeks,
        [...List.generate(8, (i) => i + 1), ...List.generate(7, (i) => i + 10)]);
    expect(english.room, 'W1201');
    expect(english.teacher, '李老师');
    final sport = result.courses.firstWhere((c) => c.name == '体育');
    expect(sport.weeks, [1, 3, 5, 7, 9, 11, 13, 15]);
    expect(sport.room, 'X操场');
  });

  test('builds the app schedule with 12 CCZU bells', () {
    const html = '''
      <table>
        <tr><th>课程名称</th><th>星期</th><th>节次</th><th>周次</th><th>教室</th></tr>
        <tr><td>高等数学</td><td>星期一</td><td>1-2</td><td>1-16</td><td>X立德楼409</td></tr>
      </table>
    ''';
    final parsed = CczuScheduleParser.parseDocuments([html]);
    final weekOne = DateTime(2026, 8, 31);
    final schedule = buildCczuSchedule(
      parsed,
      weekOne: weekOne,
      now: DateTime(2026, 9, 1),
    );
    expect(schedule.semester, '2026-2027-1');
    expect(schedule.slots, hasLength(12));
    expect(schedule.slots.first.timeRange, '08:00-08:40');
    expect(schedule.slots.last.timeRange, '20:05-20:45');
    expect(schedule.courses.single.timeRange, '08:00-09:25');
    expect(schedule.currentWeekHint, isNull);
  });
}
