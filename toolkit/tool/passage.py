"""The section's text (scanning errors fixed) split into clickable pieces, plus its footnotes."""
# Each paragraph is a list of (text, footnote). "{1337}" marks where book page 1337 begins.
PARAS = [
  [("A request for a unanimous consent agreement, including one limiting debate and fixing the time for a vote on a bill is not debatable", 156),
   ("on a demand for the regular order,", 157),
   ("except by unanimous consent;", 158),
   ("when the regular order is demanded or a point of order is made, the Chair has no recourse but to ask if there is objection;", 159),
   ("but it is the custom or practice of the Senate to indulge in a reasonable interchange of views in hopes of reaching an agreement before calling for the regular order.", 160)],
  [("The same is true in the case of a unanimous consent request to permit additional time for a report on a bill recommitted with instruction.", 161)],
  [("A Senator holding the floor in effect loses it temporarily when he submits a unanimous consent request and the Chair usually entertains a reservation of objections at his discretion,", 162),
   ("but a unanimous consent request or a request for the yeas and nays by the Senator in possession of the floor does not take the floor away from him.", 163)],
  [("A Senator, in reserving the right to object to a request for a unanimous consent agreement, is usually permitted to state briefly his position thereon,", 164),
   ("or give his reasons why such consent should be granted or withheld.", 165)],
  [("When a unanimous consent request is pending, reservation of objection occurs only at the sufferance of the Senate.", 166),
   ("When a Senator has reserved the right to object to a unanimous consent request, a call for the regular order requires that the Senator either object to the {1337} request or agree to it, since a reservation of objection occurs only at the sufferance of the Senate.", 167)],
]
FOOTNOTES = {
  156: "Dec. 13, 1924, 68-2, Record, pp. 566-68; Aug. 7, 1948, 80-2, Record, p. 10195.",
  157: "May 9, 1924, 68-1, Record, p. 8217; July 24, 1956, 84-2, Record, pp. 14228-30.",
  158: "May 8, 1924, 68-1, Record, p. 8083.",
  159: "July 24, 1954, 83-2, Record, p. 11806; Sept. 26, 1975, 94-1, Record, p. 30529.",
  160: "Dec. 13, 1924, 68-2, Record, pp. 566-68; see also Oct. 5, 1949, 81-2, Record, p. 13860; Aug. 9, 1961, 87-1, Record, p. 15246; July 24, 1954, 83-2, Record, p. 11806.",
  161: "See Oct. 5, 1949, 81-1, Record, p. 13860.",
  162: "Sept. 24, 1970, 91-2, Record, p. 33584.",
  163: "See Dec. 11, 1980, 96-1, Record, p. 33505; Dec. 20, 1979, 96-1, Record, p. 37456; Dec. 7, 1979, 96-1, Record, pp. 35085-86.",
  164: "Jan. 27, 1949, 81-1, Record, pp. 599-600; see also Apr. 18, 1953, 83-1, Record, pp. 3282-83; Dec. 13, 1924, 68-2, Record, pp. 566-68; see also Oct. 5, 1949, 81-2, Record, p. 13860; Aug. 9, 1961, 87-1, Record, p. 15246; July 24, 1954, 83-2, Record, p. 11806.",
  165: "Feb. 5, 1913, 62-3, Record, pp. 2593-95.",
  166: "May 1, 1985, 99-1, Record, p. 10035.",
  167: "Mar. 10, 1986, 99-2, Record, p. 4133.",
}
