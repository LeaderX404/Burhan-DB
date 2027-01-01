"""Future diagnostic: subdivide dominant native delta window, retaining P328 marks."""
from pathlib import Path
import sys
src,dst=map(Path,sys.argv[1:]);s=src.read_text().replace('P328|','P332|').replace('قياس_كاتب328','قياس_كاتب332')
def body(fn,edits):
 global s
 a=s.index('دالة '+fn+'(');b=s.index('\nدالة ',a+1);part=s[a:b]
 for x,y in edits:
  assert part.count(x)==1,(fn,x[:60],part.count(x))
  part=part.replace(x,y,1)
 s=s[:a]+part+s[b:]
body('جهز_دلاء_كائن',[
 ('    # تحت رأس الجيل السابق','    قياس_كاتب332("delta_split_init_begin")\n    # تحت رأس الجيل السابق'),
 ('    ضع(788536016، مسار_تحضير(مسار_مرحلة، ".worker-report"، 788639000))','    قياس_كاتب332("delta_split_init_end")\n    ضع(788536016، مسار_تحضير(مسار_مرحلة، ".worker-report"، 788639000))'),
 ('    نداء(3، رد، 0، 0)\n    اجعل دلتا','    قياس_كاتب332("delta_split_report_end")\n    نداء(3، رد، 0، 0)\n    اجعل دلتا'),
 ('    نداء(3، دلتا، 0، 0)\n    أرجع عدد','    نداء(3، دلتا، 0، 0)\n    قياس_كاتب332("delta_bucket_merge_end")\n    أرجع عدد')
])
body('ابن_جيل_كائنات',[
 ('    # الرأس السابق والشجرة المثبتة','    قياس_كاتب332("delta_begin")\n    # الرأس السابق والشجرة المثبتة'),
 ('    اجعل دلاء_متغيرة = جهز_دلاء_كائن','    قياس_كاتب332("delta_segment_verified")\n    اجعل دلاء_متغيرة = جهز_دلاء_كائن'),
 ('    اجعل طول_جديد = 0\n    إن كلمة(788704000)','    قياس_كاتب332("delta_tree_begin")\n    اجعل طول_جديد = 0\n    إن كلمة(788704000)'),
 ('    رمز_جذر(788619128، 788616000 + طول_رأس + 195)','    قياس_كاتب332("delta_tree_end")\n    رمز_جذر(788619128، 788616000 + طول_رأس + 195)'),
 ('    # البصمة مرشح مرحلي لا إقرار بالالتزام.','    قياس_كاتب332("delta_head_end")\n    # البصمة مرشح مرحلي لا إقرار بالالتزام.')
])
dst.write_text(s)
