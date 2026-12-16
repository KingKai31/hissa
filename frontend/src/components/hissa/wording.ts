/* Some server sentences use words this product does not show to people. Only the display is
   reworded; codes and the data itself are untouched. */
export const plain = (text: string) =>
  text.replace(/\bverified\b/g, 'checked').replace(/\bVerified\b/g, 'Checked').replace(/\bheirs\b/g, 'family members')
